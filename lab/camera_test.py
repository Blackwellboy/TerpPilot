"""Does lab/film.py film what really stands there? Two windows of its own on the hidden desktop, one over the other, and one that changes its colour at a moment that is written down.
    python lab/aside.py lab/camera_test.py          needs ffmpeg"""
from here import LAB, ROOT, SCRATCH
import ctypes, os, subprocess, sys, tempfile, time, tkinter
from pathlib import Path
sys.path[:0] = [ROOT, LAB]
import film, numpy as np
film.u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)); failed = []


def check(name, ok, more=""): print(("ok    " if ok else "FAIL  ") + name, more, flush=True); ok or failed.append(name)


X, Y, W, H = film.screen(); k = W / film.WIDE; root = tkinter.Tk(); root.withdraw(); wins = []
for x, y, colour in ((200, 200, "#ff0000"), (500, 400, "#00ff00")):          # places in the film, 600 by 400 each
    t = tkinter.Toplevel(root, bg=colour); t.overrideredirect(True); t.geometry(f"{round(600 * k)}x{round(400 * k)}+{X + round(x * k)}+{Y + round(y * k)}"); t.lift(); t.update(); wins.append(t)
with tempfile.TemporaryDirectory(prefix="camera-", dir=os.environ.get("TERPPILOT_OUT") or None) as home:
    file = Path(home) / "t.mkv"; end = lambda s: time.time() + s
    def wait(t):
        while time.time() < t: root.update(); time.sleep(.005)
    # the camera asks each window for its picture, so the windows have to be served while it starts
    import threading; box = []; go = threading.Thread(target=lambda: box.append(film.Recorder(file, ()))); go.start()
    while go.is_alive(): root.update(); time.sleep(.005)
    r = box[0]; wait(end(1.5)); wins[0].configure(bg="#0000ff"); root.update(); turned = time.time() - r.begun; wait(end(1.5)); wins[1].withdraw(); wait(end(1)); took = time.time() - r.begun
    stop = threading.Thread(target=lambda: box.append(r.stop())); stop.start()
    while stop.is_alive(): root.update(); time.sleep(.005)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(file), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True).stdout; shots = list(np.frombuffer(raw, np.uint8)[:len(raw) // 6220800 * 6220800].reshape(-1, 1080, 1920, 3))
    near = lambda im, x, y, bgr: all(abs(int(a) - b) < 26 for a, b in zip(im[y, x], bgr)); RED, GREEN, BLUE = (0, 0, 255), (0, 255, 0), (255, 0, 0); first, last = shots[5], shots[-1]
    check("1920 by 1080", first.shape == (1080, 1920, 3), first.shape); check("as long as the clock says: nothing faster, nothing left out", abs(len(shots) / film.RATE - took) < .3, (len(shots) / film.RATE, round(took, 2)))
    check("each window in its place", near(first, 300, 300, RED) and near(first, 1000, 700, GREEN)); check("the upper one lies over the lower one", near(first, 650, 500, GREEN)); check("a wallpaper round them", first[950, 1500].any() and not near(first, 1500, 950, RED))
    seen = next((i for i, s in enumerate(shots) if near(s, 300, 300, BLUE)), 0) / film.RATE; check("a change is in the film when it happened", 0 <= seen - turned + .04 < .3, (round(seen, 2), round(turned, 2)))
    check("a window that goes away is gone, and what was under it is there", near(last, 650, 500, BLUE) and not near(last, 1000, 700, GREEN)); print("     ", box[-1])
print("FAILED: " + ", ".join(failed) if failed else "camera: all good"); sys.exit(bool(failed))
