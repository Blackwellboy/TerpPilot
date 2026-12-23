"""The ears when something is wrong: no model, a model that breaks, a noise, a speech without end. No model, no microphone, no download.    python lab/hearing_test.py"""
import sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import app, configure, ears, parts
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:500], flush=True)


here, tried = set(), []
def whisper(name, device, **how):
    tried.append((name, device))
    if name not in here or device != "cpu": raise FileNotFoundError("model.bin")
    return Fake(model=Fake(device=device), name=name)
sys.modules["faster_whisper"] = Fake(WhisperModel=whisper)
sys.modules["onnx_asr"] = None                  # "pip install" never happened

# ---- a model that is not here
def load(use, *names):
    here.clear(); here.update(names); tried.clear()
    try: return ears.load(use, "cpu")
    except Exception as e: return e
m = load("small", "small.en"); check("the model he chose is here: nothing to say", m.name == "small.en" and not hasattr(m, "instead"), tried)
m = load("small", "base.en"); check("it is missing: another one listens, and he is told how to get it", getattr(m, "name", 0) == "base.en" and "small.en is not on this PC" in m.instead and "configure.py --ears" in m.instead, m)
m = load("parakeet", "base.en"); check("Parakeet was never downloaded: Whisper listens, and he is told", getattr(m, "name", 0) == "base.en" and "Parakeet is not on this PC" in m.instead, m)
for use in ("small", "parakeet"): m = load(use); check(f"{use}, and no model at all: it says what to do", isinstance(m, RuntimeError) and "no speech model on this PC" in str(m) and "configure.py --ears" in str(m), m)

# ---- the download is refused
def refused(*a, **k): raise OSError("no internet")
real, fetched = (configure.parts.read, configure.subprocess.run), []
setup = Path(tempfile.mkdtemp()) / "setup.toml"; setup.write_text('[ears]\nuse = "parakeet"', "utf-8"); choice = parts.read(setup)
configure.parts.read, configure.subprocess.run, sys.modules["faster_whisper"].download_model = lambda: choice, refused, fetched.append
try: configure.ears("cpu"); ok = fetched == ["base.en"]
except Exception as e: ok = e
check("Parakeet cannot be downloaded: Whisper is fetched all the same", ok is True, ok)
sys.modules["faster_whisper"].download_model = refused
try: configure.ears("cpu"); said = ""
except SystemExit as e: said = str(e)
finally: configure.parts.read, configure.subprocess.run = real
check("nothing can be downloaded: a sentence and not a crash", "Check the internet connection" in said, said)

# ---- while it listens
sure = [.99]
sys.modules["faster_whisper.vad"] = Fake(get_vad_model=lambda: lambda x: np.full(len(x) // ears.FRAME, sure[0]))
class Model:
    """Says the next thing on its list. An error on it is raised."""
    def __init__(m, *says): m.says, m.long = list(says), []
    def transcribe(m, sound, **how):
        m.long.append(len(sound) / ears.RATE); said = m.says.pop(0) if m.says else "Later words."
        if isinstance(said, Exception): raise said
        return [Fake(text=said, no_speech_prob=0., avg_logprob=-.1)], None
talk = lambda s: .2 * np.sin(np.arange(int(s * ears.RATE)) / 5) * (np.arange(int(s * ears.RATE)) % 8000 > 1500)      # like syllables: never quiet for long, never steady
def hear(model, *sounds, voice=.99, use="small", whole=True):
    sure[0] = voice; parts.NOW = dict(parts.read("no such file.toml"), ears=dict(use=use, device="cpu")); got, nothing, told = [], [], []
    e = ears.Ears(lambda text, began, ended: got.append(text), model, whole=whole, nothing=lambda: nothing.append(1), trouble=told.append); e.up.wait(5)
    for sound in sounds:
        x = np.concatenate((np.zeros(4000), sound, np.zeros(9600)))
        for i in range(0, len(x), 512): e.feed((x[i:i + 512] * 32767).astype(np.int16).tobytes())
        end = time.time() + 20
        while e.sound.qsize() and time.time() < end: time.sleep(.01)
        time.sleep(.1)
    return Fake(got=got, nothing=len(nothing), told=told, talking=e.talking, failed=e.failed)
r = hear(Model("Yeah."), talk(.8)); check("a yes from a voice is a yes", r.got == ["Yeah."], r)
r = hear(Model("Yeah.", "Yes, do it.", "Open the door."), talk(.8), talk(.8), talk(.8), voice=.2); check("words made up from a noise are nothing, and above all no yes", not r.got and r.nothing == 3 and not r.told, r)
r = hear(Model("Yeah.", "Open the door."), talk(.8), talk(.8), voice=.6); check("where it is not sure of a voice, only a yes is not believed", r.got == ["Open the door."], r)
r = hear(Model("Stop."), talk(.8), voice=.1); check("a stop always counts", r.got == ["Stop."], r)
r = hear(Model("Yeah."), talk(.8), voice=.2, use="large"); check("the other models are left as they were", r.got == ["Yeah."], r)
r = hear(Model("B" + "z" * 200), talk(.8)); check("a buzz is no word", not r.got, r)
r = hear(Model("OpenKrita."), talk(.8)); check("words that stick together come apart", r.got == ["Open Krita."], r)
for name in ("OpenAI is a company.", "OpenOffice."): r = hear(Model(name), talk(.8)); check(f"but {name} stays", r.got == [name], r)
r = hear(Model(MemoryError("full"), "Scroll down."), talk(.8), talk(.8)); check("the model breaks on one phrase: he is told, and the next one is heard", r.got == ["Scroll down."] and len(r.told) == 1 and "Say it once more" in r.told[0] and "full" in r.failed, r)
r = hear(Model(*[OSError("gone")] * 7), *[talk(.6)] * 7); check("it breaks every time: he is told twice and not seven times", not r.got and len(r.told) == 2 and "start it again" in r.told[1], r)

m = Model("the end of it, delete it"); r = hear(m, talk(40), talk(.8)); check("a speech of 40 seconds: its last words alone are no request, and he is told", len(r.told) == 1 and "too long" in r.told[0] and r.got == ["the end of it, delete it"] and m.long[0] < 3 and not r.talking, (r, m.long))
r = hear(Model(), talk(29)); check("also just over what it can read", not r.got and len(r.told) == 1, r)
r = hear(Model("A long one."), talk(20)); check("twenty seconds are fine", r.got == ["A long one."] and not r.told, r)
r = hear(Model(), talk(40), voice=.1); check("a machine that runs for 40 seconds is nobody talking", not r.told and not r.got, r)
r = hear(Model(), talk(10), whole=False); check("beside the live voice nothing is said: that one hears the long sentences", not r.told and not r.got, r)

# ---- what he sees and hears of it
s = app.Session.__new__(app.Session); seen, spoken = [], []
s.push, s.log, s.head, s.mode, s.state, s.voice = lambda **k: seen.append(k), lambda *a, **k: None, None, "", "live", Fake(say=spoken.append)
s.unheard("That was too long."); check("he sees it and hears it", seen == [dict(t="note", text="That was too long.")] and spoken == ["That was too long."], (seen, spoken))
s.state = "idle"; s.unheard("x"); check("but not when no call is open", len(seen) == 1)
print(f"{good} good, {bad} bad"); sys.exit(bool(bad))
