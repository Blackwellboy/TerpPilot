"""The ears with another model in them. No model, no microphone, no download: a stand-in answers.    python lab/engines_test.py"""
import os, sys, tempfile, time, types
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import configure, ears, parts
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:400], flush=True)


asked, answer = [], Fake(text="Open the calculator.", timestamps=[.16, .4, .8], logprobs=[-.02, -.1, -.03])
class Reads:
    def with_timestamps(s): return s
    def recognize(s, sound): asked.append(("read", len(sound), sound.dtype)); return answer
def load_model(name, **how): asked.append((name, how)); return Reads()
class Options: intra_op_num_threads = 0
sure = [.99]                                    # how much of a voice the detector hears
def detector(sound): assert len(sound) % 512 == 0; return np.full((len(sound) // 512, 1), sure[0], np.float32)
sys.modules["onnx_asr"], sys.modules["onnxruntime"] = Fake(load_model=load_model), Fake(SessionOptions=Options)
sys.modules["faster_whisper"] = types.ModuleType("faster_whisper"); sys.modules["faster_whisper.vad"] = Fake(get_vad_model=lambda: detector)
sound = np.zeros(ears.RATE, np.float32)

# ---- the setup file
def setup(text): p = Path(tempfile.mkdtemp()) / "setup.toml"; p.write_text(text, "utf-8"); return parts.read(p)
s = setup('[ears]\nuse = "parakeet"')
check("parakeet can be chosen, and says so", s["ears"]["use"] == "parakeet" and "Parakeet" in parts.told(s)["ears"], s["ears"])
check("nobody gets it without asking", parts.read("no such file.toml")["ears"]["use"] == "auto")

# ---- the model
model = ears.load("parakeet"); name, how = asked.pop()
check("on the processor, also where there is a graphics card", how["providers"] == ["CPUExecutionProvider"] and how["quantization"] == "int8" and model.model.device == "cpu", how)
check("nothing is downloaded at the start", os.environ.get("HF_HUB_OFFLINE") == "1")
check("the words come back", ears.read(model, sound) == "Open the calculator.")
answer.text = "Open x cali draw."
check("names that every listener gets wrong are mended here too", ears.read(model, sound) == "Open Excalidraw.", ears.read(model, sound))
answer.text = ""; check("silence is nothing", ears.read(model, sound) == "")
answer.text, answer.logprobs = "Kinds of work.", [-1.9, -2.2]
check("a wild guess is nothing", ears.read(model, sound) == "")
answer.text, answer.logprobs, sure[0] = "Yeah.", [-.1], .3
check("a cough that reads as a yes is nothing", ears.read(model, sound) == "", ears.read(model, sound)); sure[0] = .99
check("a real yes is a yes", ears.read(model, sound) == "Yeah.")
answer.text, answer.logprobs = "He opened the box.", [-.05]
rows, _ = model.transcribe(sound, language="en", beam_size=1, condition_on_previous_text=False, temperature=0)
r = rows[0]; check("what the PC plays can be written down with it", (r.start, r.end, r.text) == (.16, 1.0, "He opened the box.") and r.no_speech_prob < .6 and r.avg_logprob > -1 and r.compression_ratio < 2.4, r)

# ---- a whole phrase through the ears, as the microphone brings it
answer.text = "Open the calculator."; got = []
e = ears.Ears(lambda text, began, ended: got.append(text), model); e.up.wait(5)
talk = np.concatenate((np.zeros(8000), .2 * np.sin(np.arange(16000) / 5), np.zeros(9600)))
for i in range(0, len(talk), 512): e.feed((talk[i:i + 512] * 32767).astype(np.int16).tobytes())
end = time.time() + 5
while not got and time.time() < end: time.sleep(.01)
check("a phrase from the microphone", got == ["Open the calculator."] and e.failed is None, (got, e.failed))

# ---- the download
ran, fetched = [], []; asked.clear()
real = configure.parts.read, configure.subprocess.run
configure.parts.read, configure.subprocess.run = lambda: s, lambda c, **k: ran.append(c)
sys.modules["faster_whisper"] = Fake(download_model=fetched.append)
try: configure.ears("cpu")
finally: configure.parts.read, configure.subprocess.run = real
check("one command brings the package, the model, and Whisper for subtitles", len(ran) == 1 and ran[0][-1].startswith("onnx-asr") and asked[0][0] == ears.Parakeet.NAME and fetched == ["base.en"], (ran, asked, fetched))
small = setup('[ears]\nuse = "small"'); ran.clear(); configure.parts.read, configure.subprocess.run = lambda: small, lambda c, **k: ran.append(c)
try: configure.ears("cpu")
finally: configure.parts.read, configure.subprocess.run = real
check("everybody else gets what they always got", not ran and fetched[-1] == "small.en", (ran, fetched))
print(f"{good} good, {bad} bad"); sys.exit(bool(bad))
