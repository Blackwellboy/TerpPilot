"""No browser, file operations only in a freshly allocated test directory."""
import os
import sys
import tempfile
import time as clock
from pathlib import Path
from types import SimpleNamespace as F

from here import ROOT, SCRATCH
sys.path.insert(0, ROOT)
import pickers
from pc import Trouble

scratch = Path(SCRATCH)

# ---- offline fixture ----
def run(folder, act, label, pressed, now, arrivals):
    start = clock.time() + 120  # file birth times precede the entire synthetic request
    elapsed, effects = 0., []

    def put(name, delay):
        path = folder / name
        path.write_bytes(b"synthetic")
        os.utime(path, (start + delay, start + delay))

    def advance(seconds):
        nonlocal elapsed
        was = elapsed
        elapsed += seconds
        for delay, name in arrivals:
            if elapsed >= delay and not (folder / name).exists():
                put(name, delay)
        if was < .2 <= elapsed:
            if label == "stopped":
                request.halt = True
            if label == "changed":
                put("new.txt", .2)
            if label == "replaced":
                put("incoming.txt", -.2)
                (folder / "incoming.txt").replace(folder / "new.txt")
            if label.startswith("temporary"):
                (folder / "other.tmp").unlink()

    def writing(path):
        return label == "busy" or (label in {"second-during-unlock", "stopped", "changed", "replaced", "unlocks"} and elapsed < .5)

    def wait(test, seconds, every):
        end = elapsed + seconds
        while not test():
            if elapsed > end:
                return False
            advance(every)
        return True

    put("old.txt", -50)
    if label.startswith("temporary"):
        put("other.tmp", -.5)
    advance(0)
    files = F(files=F(places={"downloads": [folder]}), found=[], fresh=0)
    files.open = files.show = lambda path: effects.append(Path(path).name)
    files.do_file = lambda *args: effects.append(Path(files.found[0]).name)
    pilot = F(steps=[dict(do="click")] if pressed else [], began=start - 1)
    said = "close this and open the download" if label == "dismiss" else f"click download then {act} the download"
    if label.startswith("follow-up"):
        said = f"{act} it when the download is done"
    if label == "older-explicit":
        said = f"{act} the download"
    request = F(host=F(terppilot=pilot, said=said), halt=False, files=files, SLOW=15)
    prior = pickers.time, pickers.written_to, pickers.until
    pickers.time = F(time=lambda: start + elapsed, perf_counter=lambda: start + elapsed, sleep=advance)
    pickers.written_to, pickers.until = writing, wait
    try:
        pickers.Pickers.download(request, dict(now=now, then=act, to="inert"), None)
    except Trouble:
        if files.found:
            effects.append("stale selection")
    finally:
        pickers.time, pickers.written_to, pickers.until = prior
    return effects, round(elapsed, 1)


failed = 0
for act in ("open", "move"):
    for label, pressed, now, arrivals, want in (
        ("failed-after-press", True, True, [], []),
        ("slow-after-press", True, True, [(8, "new.txt")], ["new.txt"]),
        ("delayed", True, False, [(8, "new.txt")], ["new.txt"]),
        ("failed", True, False, [], []),
        ("two-arrivals", True, False, [(2, "one.txt"), (2, "two.txt")], []),
        ("two-already", True, True, [(-.8, "one.txt"), (-.2, "two.txt")], []),
        ("already-complete", True, True, [(-.2, "new.txt")], ["new.txt"]),
        ("older-explicit", False, True, [], ["old.txt"]),
        ("follow-up-failed", False, False, [], []),
        ("follow-up-slow", False, False, [(8, "new.txt")], ["new.txt"]),
        ("dismiss", True, True, [], ["old.txt"]),
        ("temporary-ready", True, False, [(-.2, "new.txt")], ["new.txt"]),
        ("temporary-failed", True, True, [], []),
        ("busy", True, True, [(-.2, "new.txt")], []),
        ("unlocks", True, True, [(-.2, "new.txt")], ["new.txt"]),
        ("second-during-unlock", True, True, [(-.2, "new.txt"), (.2, "two.txt")], []),
        ("stopped", True, True, [(-.2, "new.txt")], []),
        ("changed", True, True, [(-.2, "new.txt")], []),
        ("replaced", True, True, [(-.2, "new.txt")], []),
    ):
        if label == "dismiss" and act != "open":
            continue
        with tempfile.TemporaryDirectory(dir=scratch) as folder:
            got, elapsed = run(Path(folder), act, label, pressed, now, arrivals)
            print("PASS" if got == want else "FAIL", act, label, got, elapsed)
            failed += got != want
sys.exit(bool(failed))
