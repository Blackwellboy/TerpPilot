"""Paint itself: a drawing lands on its page, goes away again, and what else is on the page stays as it is. python lab/paint_test.py [folder for the pictures] (opens Paint for a minute, and borrows the clipboard)"""
import io
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace as Fake

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import page as _first       # it sets how Windows' accessibility starts, before anything else does
import numpy as np
from PIL import Image, ImageDraw
import hands
import native
import pilot
import strokes
import system
import undo
from pc import Trouble

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else None
bad, u, c = 0, native.u, strokes.c
CAT = [{"draw": [{"k": "path", "d": [["M100 300 C 300 100 700 100 900 300 L 900 700 L 100 700 Z", "white"]]}]}, {"draw": [{"k": "path", "d": [["M300 400 L 700 400 L 500 600 Z", "red"]]}]}]
RING = [dict(k="ellipse", x=300, y=300, w=400, h=400, tone="red", fill=False)]


def check(name, ok, more=""):
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", name, more if not ok else "", flush=True)
    return ok


def paints():
    """The Paint windows there are."""
    out, each = [], c.WINFUNCTYPE(c.c_bool, c.c_void_p, c.c_void_p)
    u.EnumWindows(each(lambda h, _: bool(u.IsWindowVisible(c.c_void_p(h)) and native.kind(h) == strokes.PAINT and out.append(h)) or True), 0)
    return out


def look(name, page=None):
    """The window now, or just its page. Kept as a picture when somebody wants to see it."""
    image = strokes.picture(h)[0]
    if OUT:
        OUT.mkdir(parents=True, exist_ok=True)
        Image.fromarray(image[..., 2::-1]).save(OUT / f"{name}.png")
    return image if page is None else image[page[1]:page[3], page[0]:page[2]].astype(int)


def his(draws, name):
    """Something that is not TerpPilot's comes onto the page."""
    x0, y0, x1, y1 = pen.sheet(window)[1]
    image = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
    draws(ImageDraw.Draw(image), x1 - x0, y1 - y0)
    out = io.BytesIO()
    image.save(out, "PNG")
    with strokes.Clip() as clip:
        clip.fill([(u.RegisterClipboardFormatW("PNG"), out.getvalue())])
        u.PostMessageW(c.c_void_p(h), 0x111, 0xE125, 0)
        time.sleep(2)
    pen.let_go(window)
    time.sleep(1.5)
    return look(name)


def tries(what, *a, **k):
    """What it said when it did not do it, or nothing."""
    try:
        what(*a, **k)
    except (Trouble, undo.Left, undo.Gone) as e:
        return str(e)


had = paints()
native.launch(r"shell:AppsFolder\Microsoft.Paint_8wekyb3d8bbwe!App")
system.until(lambda: set(paints()) - set(had), 120, .5)
new = [x for x in paints() if x not in had]
check("Paint opened", len(new) == 1, new)
if not new:
    each = c.WINFUNCTYPE(c.c_bool, c.c_void_p, c.c_void_p)
    u.EnumWindows(each(lambda h, _: u.IsWindowVisible(c.c_void_p(h)) and print("   ", native.kind(h), native.title(h) if hasattr(native, "title") else "") or True), 0)
    if OUT:
        from PIL import ImageGrab
        OUT.mkdir(parents=True, exist_ok=True)
        ImageGrab.grab(all_screens=True).save(OUT / "none.png")
    os._exit(1)
h, pid = new[0], c.c_ulong()
u.GetWindowThreadProcessId(c.c_void_p(h), c.byref(pid))
time.sleep(4)
window = pilot.Window(hands.Hands(), pid.value, h)
mind = Fake(ask=lambda text, feed: [feed(json.dumps(x) + "\n") for x in CAT], drop=lambda: True)
me = Fake(past=undo.Past(), check=lambda: None)
me.past.begin()
pen = strokes.Strokes(Fake(goal="draw it in Paint", said="", order="", shown=0, log=lambda *a, **k: print("   ", a, k), brain=lambda kind: mind, desktop=Fake(open=lambda name: window), terppilot=me))
try:
    window.read()
    print("   ", [(r["role"], r.get("label"), r.get("value"), r.get("frame"), r.get("actions")) for r in window.rows.values() if r["role"] in ("Pane", "Slider")])
    image, page_, much = pen.sheet(window)
    look("1-empty")
    print("    the page", page_, "of", image.shape[1::-1], "enlarged", much)
    white = (image[page_[1]:page_[3], page_[0]:page_[2]] > 252).all(2).mean()
    check("its page is found, and it is white", white > .97 and page_[2] - page_[0] > 200 and page_[3] - page_[1] > 150, (page_, white))

    began = time.perf_counter()
    said = tries(pen.paint, window, shapes=RING)
    after = look("2-ring", page_)
    red = (after[..., 2] - after[..., 0] > 60)
    ys, xs = np.nonzero(red) if red.any() else (np.zeros(1), np.zeros(1))
    check("a red circle is on the page, and it is round", not said and red.sum() > 200 and abs(np.ptp(xs) - np.ptp(ys)) < .06 * np.ptp(xs) + 4, (said, int(red.sum()), int(np.ptp(xs)), int(np.ptp(ys))))
    print(f"     {1000 * (time.perf_counter() - began):.0f} ms")
    said = undo.take(me, dict(do="undo"))
    check("undo that takes it off again", said and said[0] and (look("3-undone", page_) > 252).all(2).mean() > .97, said)

    band = his(lambda d, w, h_: d.rectangle((0, 0, w, h_ // 4), fill=(40, 120, 200, 255)), "4-band")
    was, found = band[page_[1]:page_[3], page_[0]:page_[2]].astype(int), pen.sheet(window)[1]
    check("a picture from edge to edge at the top is still the page", max(abs(a - b) for a, b in zip(found, page_)) <= 3, (found, page_))
    said = tries(pen.paint, window, "a cat")
    now = look("5-cat", page_)
    changed = np.abs(now - was).max(2) > 60
    check("a picture is drawn beside it, step by step", not said and changed.sum() > 200, (said, int(changed.sum())))
    check("and nothing of it is on what was there", not changed[was.min(2) < 200].any(), int(changed[was.min(2) < 200].sum()))
    said = undo.take(me, dict(do="undo"))
    pen.still(h, page_)             # let Paint finish the previous undo before placing the next drawing
    check("undo that takes the picture off, and leaves the rest", said and said[0] and (np.abs(look("6-undone", page_) - was).max(2) > 60).sum() < 40, said)

    previous = me.past.count
    said = tries(pen.paint, window, "a cat")
    cat = look("6-cat-again", page_)
    changed = (np.abs(cat - was).max(2) > 60) & page_.free()
    jobs = me.past.jobs()
    check("the second cat is on the page and has its own undo", said is None and changed.sum() > 200 and jobs and jobs[0][0].kind == "drawing" and jobs[0][0].n > previous,
          (said, int(changed.sum()), previous, me.past.count))
    his(lambda d, w, h_: d.rectangle((w - 40, h_ - 30, w - 20, h_ - 20), fill=(0, 0, 0, 255)), "7-his")
    was = look("8-before", page_)
    mark = (was.max(2) < 60) & (np.abs(was - cat).max(2) > 60) & page_.free()
    check("his black mark is visible after the second cat", mark.sum() > 40, int(mark.sum()))
    said = undo.take(me, dict(do="undo"))
    left = look("9-left", page_)
    check("what he drew after that is not taken away with it, and he hears why", said and not said[0] and "changed" in said[1] and (np.abs(left - was).max(2) > 60).sum() < 40, said)
    undo.take(me, dict(do="undo"))

    # enlarged: what is pasted is enlarged with the page, and the page is larger than the window
    zoom = next(i for i, x in window.read().rows.items() if x["role"] == "Slider" and x.get("label") == "Zoom")
    window.hands.call("set_value", **window.at, element_token=f"{window.snapshot}:{zoom}", value="200")
    time.sleep(2)
    page_, much = pen.sheet(window)[1:]
    was = look("10-large", page_)
    print("    the page", page_, "enlarged", much)
    if check("the page is enlarged", much > 1.4, much):
        said = tries(pen.paint, window, shapes=RING)
        now = look("11-large-ring", page_)
        changed = np.abs(now - was).max(2) > 60
        ys, xs = np.nonzero(changed) if changed.any() else (np.zeros(1), np.zeros(1))
        check("a circle on the enlarged page, and it is round", not said and changed.sum() > 200 and abs(np.ptp(xs) - np.ptp(ys)) < .06 * np.ptp(xs) + 6, (said, int(changed.sum()), int(np.ptp(xs)), int(np.ptp(ys))))
        check("  and on nothing that was there", not changed[was.min(2) < 200].any())
        said = undo.take(me, dict(do="undo"))
        check("  and undo takes it off", said and said[0] and (np.abs(look("12-large-undone", page_) - was).max(2) > 60).sum() < 40, said)
finally:
    look("last")
    subprocess.run(["taskkill", "/F", "/PID", str(pid.value)], capture_output=True, creationflags=0x08000000)
print("all good" if not bad else f"{bad} failed")
os._exit(bool(bad))
