"""Real apps on a virtual screen of its own, read by eye: python lab/eyes_live.py [folder for the pictures]

It says how many of the words that are known to be in each window were read, and how long that took.
"""
from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parent.parent), str(HERE.parent)]
DISPLAY = os.environ.get("TERP_LAB_DISPLAY", ":118")
TEXT = """Dear neighbours,

the plumber comes on Tuesday at nine. On Tuesday morning the water is off until noon.
Please keep the cellar door open on Monday evening, so that the work can start on time.
The invoice 2048 over 19.99 was paid on 24.12.2026. Room 305 is free again from 14:30.

Thank you, Ada Nowak
"""
PAGE = """<!doctype html><title>Practice page</title><body style="font:15px sans-serif;margin:30px;%s"><h1>Harbour lights and paper boats</h1>
<div style="columns:2"><p>%s</p><p>Second column with other words: bookbinding, watercolour, pottery, swimming goggles.</p></div>
<button>Save changes</button> <button style="background:#1a73e8;color:white;border:0;border-radius:6px;padding:8px 16px">Continue</button> <a href="#">Forgotten something?</a><p style="font-size:11px;color:#888">Small print: prices may change without notice.</p>"""


def words(t):
    return [w for w in re.sub(r"<[^>]*>", " ", t).split() if any(c.isalnum() for c in w)]


def chromium():
    for p in ("/opt/pw-browsers/chromium", *map(shutil.which, ("chromium", "chromium-browser", "google-chrome"))):
        if p and os.path.isfile(p):
            return p


def inside(to: Path) -> int:
    from PIL import Image
    from terp.desktops import pick
    from terp.eyes import Eyes, compare, rows_from_picture
    desk = pick()
    eyes = Eyes(desk, lambda: True)
    t = time.perf_counter()
    eyes.warm()
    print(f"desktop {desk.name}, text recognition ready after {1000 * (time.perf_counter() - t):.0f} ms", flush=True)
    note = to / "note.txt"
    note.write_text(TEXT)
    light, dark = to / "light.html", to / "dark.html"
    light.write_text(PAGE % ("", TEXT))
    dark.write_text(PAGE % ("background:#1e1e22;color:#ddd", TEXT))
    browser, here = chromium(), os.path.dirname(HERE)
    def web(f, scale="1"):
        return [browser, "--no-sandbox", "--no-first-run", "--disable-gpu", "--password-store=basic", "--disable-background-networking", f"--user-data-dir={to}/profile-{f.stem}-{scale}", f"--force-device-scale-factor={scale}", "--window-size=1500,900", f"--app=file://{f}"]
    form = "File Edit View Order Stock Name Notes Country Amount Size Gift wrap Express Standard Place order Delete all Refund Nothing ordered yet Desk lamp Wall clock Red chair Blue chair Bookshelf"
    all_ = [("xterm", ["xterm", "-fa", "DejaVu Sans Mono", "-fs", "11", "-geometry", "110x30", "-e", f"cat '{note}'; sleep 60"], words(TEXT)),
            ("xterm, old bitmap font", ["xterm", "-geometry", "110x30", "-e", f"cat '{note}'; sleep 60"], words(TEXT)),
            ("zenity", ["zenity", "--question", "--title", "Practice", "--text", "Delete all orders? This can not be undone.", "--ok-label", "Delete", "--cancel-label", "Keep them"], words("Delete all orders? This can not be undone. Delete Keep them")),
            ("GTK 3 form", [sys.executable, f"{here}/practice_gtk3.py", str(to / "s3.json")], words(form)),
            ("GTK 4 form", [sys.executable, f"{here}/practice_gtk4.py", str(to / "s4.json")], words("Name Notes Country Place order Delete all")),
            ("gnome-calculator", ["gnome-calculator"], ["Undo", "7", "8", "9", "4", "5", "6", "1", "2", "3", "0", "mod"]),
            *([("page", web(light), words(PAGE % ("", TEXT))[2:]), ("page, dark", web(dark), words(PAGE % ("", TEXT))[2:]), ("page, 200 percent", web(light, "2"), words(PAGE % ("", TEXT))[2:])] if browser else [])]
    bad = hit = known = 0
    for name, line, said in all_:
        if not shutil.which(line[0]):
            continue
        had = {w.pid for w in desk.windows()}
        p = subprocess.Popen(line, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        try:
            end = time.time() + 15
            while time.time() < end and not [w for w in desk.windows() if w.pid not in had]:
                time.sleep(.1)
            time.sleep(1.5)
            w = next((w for w in desk.windows() if w.pid not in had), None)
            if w is None:
                print(f"BAD  {name}: no window")
                bad += 1
                continue
            s = desk.screen(w)
            t = time.perf_counter()
            bare = eyes.sight(s, words=False)
            a = time.perf_counter()
            if bare is None:
                print(f"BAD  {name}: {eyes.why}")
                bad += 1
                continue
            bare.image
            b = time.perf_counter()
            full = eyes.sight(s)
            c = time.perf_counter()
            again = eyes.sight(s)
            d = time.perf_counter()
            got = Counter(re.sub(r"[^\w.:%]", "", x.text).strip(".:") for l in full.lines for x in l.words)
            want = Counter(re.sub(r"[^\w.:%]", "", x).strip(".:") for x in said)
            n, all_n = sum((got & want).values()), sum(want.values())
            hit, known = hit + n, known + all_n
            rows = rows_from_picture(full)
            still = not compare(full, again)
            print(f"{'ok  ' if n >= .9 * all_n else 'BAD '} {name}: {n} of {all_n} words, {full.frame.w}x{full.frame.h}, picture {1000 * (a - t):.0f} ms, small one {1000 * (b - a):.0f} ms, with words {1000 * (c - b):.0f} ms, again {1000 * (d - c):.0f} ms, still {still}"
                  f"; buttons {[r.label for r in rows if r.kind == 'button'][:12]}; missed {list((want - got).elements())[:10]}", flush=True)
            bad += n < .9 * all_n
            Image.fromarray(full.gray).save(to / (re.sub(r"\W+", "-", name) + ".png"))
        finally:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
            time.sleep(.3)
    s = eyes.sight()
    print("whole desktop", s and s.frame, eyes.why)
    print(f"{hit} of {known} words, {100 * hit / max(1, known):.1f} percent", flush=True)
    return bad


def outside(to: Path) -> int:
    run = tempfile.mkdtemp(prefix="terp-eyes-")
    os.chmod(run, 0o700)
    env = dict(os.environ, DISPLAY=DISPLAY, XDG_RUNTIME_DIR=run, TERPPILOT_HOME=run, HOME=run, GDK_BACKEND="x11", XDG_SESSION_TYPE="x11", NO_AT_BRIDGE="0")
    env.pop("WAYLAND_DISPLAY", None)
    x = subprocess.Popen(["Xvfb", DISPLAY, "-screen", "0", "1920x1080x24", "-nolisten", "tcp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    wm = None
    try:
        time.sleep(1)
        wm = subprocess.Popen(["openbox"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(.5)
        return subprocess.run(["dbus-run-session", "--", sys.executable, str(HERE), "--inside", str(to)], env=env, timeout=240).returncode
    finally:
        for p in (wm, x):
            if p:
                p.terminate()
                p.wait(5)
        shutil.rmtree(run, ignore_errors=True)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--inside"]:
        sys.exit(inside(Path(a[1])))
    to = Path(a[0]) if a else Path(tempfile.mkdtemp(prefix="terp-eyes-pictures-"))
    to.mkdir(parents=True, exist_ok=True)
    sys.exit(min(1, outside(to)))
