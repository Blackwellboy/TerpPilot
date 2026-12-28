"""How much sound the speech model is given for a phrase: his words and some silence, not thirty seconds of filling, and no more threads than cores. No model and no microphone.    python lab/filling_test.py"""
from here import ROOT
import sys; sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
from types import SimpleNamespace as Fake
import ears, likely, wake


class Model:
    """Only remembers how much it was given."""
    def __init__(self): self.given = []
    def encode(self, features): self.given.append(features.shape[-1]); self.last = features; return features


def phrase(seconds): f = np.zeros((80, 3000), np.float32); f[:, :int(100 * seconds)] = -1.5; f[:, 50:60] = 0; return f          # a stretch of zeros inside is no end


bad = []
m = Model(); ears.brisk(m)
m.encode(phrase(2)); m.given[-1] == 3000 or bad.append("cut, though take() did not ask for it")
m.short.on = True
for seconds, most in ((.6, 2000), (2, 2000), (16.9, 2000), (18, 2100), (27.9, 3000), (30, 3000)):
    f = phrase(seconds); m.encode(f); got = m.given[-1]
    if got != most or not np.array_equal(m.last, f[:, :got]) or f[:, got:].any(): bad.append(f"{seconds} s: given {got}, not {most}")
m.encode(np.zeros((80, 3000), np.float32)); m.given[-1] == 2000 or bad.append("nothing at all was said")
for odd in (np.zeros((80, 500), np.float32), np.zeros((1, 80, 3000), np.float32)):         # the start phrase cuts it by itself, and several at once are left alone
    m.encode(odd); m.given[-1] == odd.shape[-1] or bad.append(f"{odd.shape} was cut")


class Net:
    """As ctranslate2 does it: more frames than it was given are an error, and one of its frames is two of these."""
    def align(self, sound, start, texts, frames):
        if frames[0] > 2 * sound.shape[1]: raise ValueError(f"Invalid num_frames value ({frames[0]}): expected at most {2 * sound.shape[1]}")
        return [Fake(text_token_probs=[.9], alignments=[(0, 0)])]


for wide, room in ((3000, 1000), (3000, 3000), (500, 500)):        # the start phrase with a graphics card, with a model that is left alone, and without a card
    p = wake.Phrase.__new__(wake.Phrase); p.wide, p.model, p.tokens = wide, Fake(model=Net()), Fake(sot_sequence=[], encode=lambda t: [1])
    j = likely.Judge.__new__(likely.Judge); j.net, j.tokens, j.last = Net(), p.tokens, Fake(sound=np.zeros((1, room // 2, 8)))
    for name, ask in (("start phrase", lambda: p.weigh(j.last.sound, "Hey Terp")), ("names", lambda: j.weigh(["one"])), ("times", lambda: j.times(["one"], 28.0))):
        try: ask()
        except ValueError as e: bad.append(f"{name}, {wide} wide and {room} given: {e}")
was = ears.os.cpu_count
for cores, want in ((2, 2), (4, 4), (6, 6), (16, 6), (None, 4)):
    ears.os.cpu_count = lambda: cores; ears.hands_free() == want or bad.append(f"{cores} cores: {ears.hands_free()} threads, not {want}")
ears.os.cpu_count = was
for said, want in (("Next tab. Next tab. Next tab", True), ("stop stop", True), ("Open it. Open it. Open", True), ("Go to home.", False), ("", False), ("Stop.", False), ("no no wait make that four", False),
                   ("Next tab. Next tap.", True), ("Close tab. Close tabs.", True), ("Turn it up. Turn it down.", False), ("Open the first tab. Open the third tab.", False), ("yes yeah", False)):
    ears.over_again(said) == want or bad.append(f"{said!r}: said over again? {not want}")


class Writer(Model):
    """Writes a phrase down twice when it gets less filling."""
    many, wrong = False, True
    twice, once = "Next tab. Next tab.", "Next tab."
    def transcribe(self, sound, **how): return (Fake(text=self.twice if self.encode(phrase(1)).shape[1] < 3000 and self.wrong else self.once, no_speech_prob=0, avg_logprob=0, tokens=[]) for _ in range(1)), None


w = Writer(); ears.brisk(w); found, _ = ears.take(w, np.zeros(16000, np.float32)); (found[0].text, w.given) == ("Next tab.", [2000, 3000]) or bad.append(f"written twice: {found[0].text} {w.given}")
w.wrong, w.given = False, []; ears.take(w, np.zeros(16000, np.float32)); w.given == [2000] or bad.append(f"read again without a reason: {w.given}")
for twice, given in (("Next tab. Next tap.", [2000, 3000]), ("Stop. Stop. Stop!", [2000]), ("Don't stop. Don't stop.", [2000, 3000])):
    w.wrong, w.given, w.twice = True, [], twice; ears.read(w, np.zeros(16000, np.float32)); w.given == given or bad.append(f"{twice}: read with {w.given}, not {given}")
w.given, w.twice = [], "Stop. Stop."; ears.take(w, np.zeros(16000, np.float32)); w.given == [2000, 3000] or bad.append("dictated, two stops are two words, and were not read again")


class Unsure(Writer):
    def transcribe(self, sound, **how):
        short = self.encode(phrase(1)).shape[1] < 3000
        text, score = (self.first, -.82) if short else (self.second, self.score)
        return iter([Fake(text=text, no_speech_prob=self.quiet, avg_logprob=score, tokens=[])]), None


for first, second, score, quiet, want, reads in (
        ("Stop", "Stop.", -.63, .02, "stop", [2000, 3000]),
        ("Stop", "Stop.", -.85, .02, "", [2000, 3000]),
        ("Stop", "Yes", -.1, .02, "", [2000, 3000]),
        ("Stop", "Open Mail", -.1, .02, "", [2000, 3000]),
        ("Stop", "Don't stop", -.1, .02, "", [2000, 3000]),
        ("Stop", "Stop", -.1, .96, "", [2000]),
        ("Yes", "Yes", -.1, .02, "", [2000]),
        ("Shop", "Stop", -.1, .02, "", [2000])):
    w = Unsure(); ears.brisk(w)
    w.first, w.second, w.score, w.quiet = first, second, score, quiet
    actual = ears.read(w, np.zeros(16000, np.float32))
    if actual.lower().rstrip(".") != want or w.given != reads:
        bad.append(f"uncertain {first!r} then {second!r}: {actual!r}, {w.given}")


class Judged(Writer):
    model = Fake(device="cpu", is_multilingual=False); hf_tokenizer = None
w = Judged(); ears.brisk(w); j = likely.Judge.__new__(likely.Judge)
import faster_whisper.tokenizer as ft; was, ft.Tokenizer = ft.Tokenizer, lambda *a, **k: None
j.__init__(w); ft.Tokenizer = was
ears.take(w, np.zeros(16000, np.float32)); j.last.sound.shape[1] == 3000 or bad.append("the judge weighs names on the first reading, and the words are from the second")
w.wrong = False; ears.take(w, np.zeros(16000, np.float32)); j.last.sound.shape[1] == 2000 or bad.append("the judge has another sound than the one that was read")
class Broken(Writer):
    def transcribe(self, *a, **k): return (1 / 0 for _ in range(1)), None
w = Broken(); ears.brisk(w)
try: ears.take(w, np.zeros(16000, np.float32)); bad.append("what went wrong was kept quiet, and the model would not be loaded again")
except ZeroDivisionError: pass
w.short.on and bad.append("the others get less filling as well")
for b in bad: print("WRONG", b)
print("good" if not bad else "not good"); sys.exit(bool(bad))
