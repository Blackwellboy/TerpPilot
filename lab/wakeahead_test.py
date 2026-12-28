"""What he says behind his start phrase, or while he holds the key, is read while he is quiet, not after that. The real Wake with stand-in ears; no speech model, no sound.    python lab/wakeahead_test.py"""
from here import ROOT
import sys; sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
from types import SimpleNamespace as Fake
import numpy as np
import ears, wake

FRAME, bad = ears.FRAME, []
VOICE, SOFT, QUIET = .1, .011, .0001        # SOFT: a voice, but far below the loudest moment
ears.voices = lambda: lambda frame: float(np.abs(frame).max() > .01)


def said(*parts):
    """[(frame when it was read, how much of it)], and at which frame it was handed over. parts: (loudness, frames) behind the phrase."""
    now, reads, handed = [0], [], []
    ears.read = lambda model, sound, names=None: reads.append((now[0], len(sound) // FRAME)) or f"Hey Terp, words {len(reads)}."
    s = Fake(ears=Fake(model="m", feed=lambda d: None), names=None, state="over", voice=Fake(kind="chatgpt"), push=lambda **k: None, brief=lambda: None, survive=lambda *a: bad.append(repr(a)))
    w = wake.Wake.__new__(wake.Wake); w.s, w.mode, w.told, w.at = s, "", "Hey Terp", 0.0; w.fresh(); w.hand = lambda text: handed.append((now[0], text)) or True
    w.kept, w.levels = [np.full(FRAME, VOICE, np.float32)] * 30, []; w.top = VOICE; w.woke()
    for level, many in parts:
        for _ in range(many): now[0] += 1; w.goes_on(np.full(FRAME, level, np.float32))
    return reads, handed


def check(name, got, want):
    if got != want: bad.append(name); print(f"WRONG {name}\n   got  {got}\n   want {want}")


check("read after a fifth of a second of quiet, handed over at the end of it", said((VOICE, 20), (QUIET, 30)), ([(26, 56)], [(42, "Words 1.")]))
check("he goes on after a pause: all of it counts", said((VOICE, 20), (QUIET, 12), (VOICE, 20), (QUIET, 30)), ([(26, 56), (58, 88)], [(74, "Words 2.")]))
check("a last word said softly is not lost", said((VOICE, 20), (QUIET, 8), (SOFT, 5), (QUIET, 20)), ([(26, 56), (42, 72)], [(42, "Words 2.")]))
check("a television behind him: read twice, not at every moment", len(said((VOICE, 20), (SOFT, 30))[0]), 2)
check("the next breath", said((VOICE, 20), (QUIET, 30), (VOICE, 20), (QUIET, 30))[1], [(42, "Words 1."), (92, "Hey Terp, words 2.")])


# ---- the held key ---------------------------------------------------------
def held(*parts):
    """[how much was read each time], and the words that were handed over when the key came up."""
    reads, handed = [], []
    ears.read = lambda model, sound, names=None: reads.append(len(sound) // FRAME) or f"words {len(reads)}"
    w = wake.Wake.__new__(wake.Wake); w.s = Fake(ears=Fake(model="m", feed=lambda d: None), names=None, state="over", push=lambda **k: None); w.told, w.at, w.pressed = "", 1.0, 0.0
    w.fresh(); w.mode = "held"; w.hand = handed.append
    for level, many in parts:
        for _ in range(many): w.take((1.0, (np.full(FRAME, level) * 32767).astype(np.int16).tobytes()))
    w.take("release"); return reads, handed


check("he stops, then lets go: read once, before the key is up", held((VOICE, 20), (QUIET, 9)), ([26], ["words 1"]))
check("he lets go in the middle of a word", held((VOICE, 20), (QUIET, 3)), ([23], ["words 1"]))
check("he goes on after a pause: all of it is read when he lets go", held((VOICE, 20), (QUIET, 12), (VOICE, 20)), ([26, 52], ["words 2"]))
check("two pauses", held((VOICE, 20), (QUIET, 12), (VOICE, 20), (QUIET, 9)), ([26, 58], ["words 2"]))
check("a last word said softly", held((VOICE, 20), (QUIET, 8), (SOFT, 5), (QUIET, 9)), ([26, 42], ["words 2"]))
ears.voices = lambda: lambda frame: 0.0 if np.abs(frame).max() < .05 else 1.0
check("something that may not be a voice, but is loud enough for one", held((VOICE, 20), (QUIET, 8), (.04, 3), (QUIET, 9)), ([26, 40], ["words 2"]))
check("a long talk in two pieces", held((VOICE, wake.LONG), (VOICE, 20), (QUIET, 9)), ([wake.LONG, 26], ["words 1 words 2"]))
check("a pause at the end of a full piece belongs to that piece only", held((VOICE, wake.LONG - 8), (QUIET, 8), (VOICE, 20)), ([wake.LONG - 2, 20], ["words 1 words 2"]))
print("good" if not bad else "not good"); sys.exit(bool(bad))
