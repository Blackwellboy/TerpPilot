"""A short command that only the voice service has written down is looked at when its words are old enough, and not up to 25 ms later. No sound, no model.    python lab/ontime_test.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src")); sys.stdout.reconfigure(encoding="utf-8")
import app

s, bad, real = app.Session.__new__(app.Session), [], app.time


class Clock:
    """Only as late as it is told."""
    now = 100.0
    def __getattr__(self, name): return getattr(real, name)
    def perf_counter(self): return self.now


app.time = clock = Clock(); clock.now = 100.0
s.wrote = 0.0; s.next_look() == .025 or bad.append("nothing was said, and still it looks more often")
for old in app.EARLY:
    for k in range(50):                         # wherever its looks happen to fall
        s.wrote, clock.now, looks = 100.0, 100.0 + k * .0005, 0
        while clock.now - s.wrote < old: clock.now += s.next_look(); looks += 1
        late = clock.now - s.wrote - old
        if late > .0012 or looks > old / .025 + 3: bad.append(f"{old} s: {1000 * late:.1f} ms late after {looks} looks")
app.time = real
for b in bad: print("WRONG", b)
print("good" if not bad else "not good"); sys.exit(bool(bad))
