"""The names the ears are told before they listen. No model, no microphone, no windows.    python lab/nearby_test.py"""
import sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import app, ears, nearby, parts
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:400], flush=True)


# ---- which names
line = nearby.names([("notepad.exe", "shopping.txt - Notepad"), ("chrome.exe", "How to bake bread - YouTube")], [("Old Photos", 1), ("Tax_Receipts", 9), ("Quokka", 5)], ["Krita", "Krita Help", "Uninstall Krita", "Python 3.13 (64-bit)"])
check("open windows first, then the folders used last, then apps", line == "Notepad, YouTube, chrome, Tax Receipts, Quokka, Old Photos, Krita, Python 3.13", line)
many = nearby.names([], [(f"Folder {chr(65 + n // 26)}{chr(65 + n % 26)}x", n) for n in range(300)], [f"App {chr(65 + n // 26)}{chr(65 + n % 26)}x" for n in range(300)]).split(", ")
check("never more than fit, and the apps get their share", len(many) == nearby.MOST and sum(x.startswith("Folder") for x in many) == nearby.FOLDERS and many[0] == "Folder LNx", (len(many), many[:3]))
for name in ("3f9a-88120-aa", "12345", "a", "", "A very long name that nobody would ever say", "$RECYCLE.BIN backup 20261223"): check(f"{name!r} is no name to say", nearby.tidy(name) == "", nearby.tidy(name))

# ---- where they come from
files = Fake(lock=threading.RLock(), dirs={"C:\\x": [("Quokka", "folder", 0, 1, 5), ("list.txt", "txt", 3, 1, 9), (".git", "folder", 0, 1, 9)]}, inside=lambda name, ext: ext == "folder" and not name.startswith("."))
s = app.Session.__new__(app.Session); looks = []
s.host, s.desktop, s.state = Fake(addons=dict(system=Fake(files=files))), Fake(windows=lambda: looks.append(1) or [dict(app_name="krita.exe", title="Untitled - Krita")], apps=None), "live"
check("windows and folders, and no files", s.nearby() == "Krita, Quokka", s.nearby())
s.host.addons.clear(); check("also without the system add-on", s.nearby() == "Krita", s.nearby())
s.state, n = "idle", len(looks); check("nothing is looked at between calls", s.nearby() is None and len(looks) == n)

# ---- the ears
class Whisper:
    def __init__(w): w.told = []
    def transcribe(w, sound, **how): w.told.append(how.get("hotwords")); return [Fake(text=" Open Krita.", no_speech_prob=0., avg_logprob=-.1)], None
sound = np.zeros(ears.RATE, np.float32)
w = Whisper(); check("without names it is asked as before", ears.read(w, sound) == "Open Krita." and w.told == [None], w.told)
class Loops(Whisper):
    def transcribe(w, sound, **how): w.told.append(how.get("hotwords")); return [Fake(text=" Krita," * 40 if w.told[-1] else " Cough.", no_speech_prob=0., avg_logprob=-.1)], None
w = Loops(); check("a name over and over is read again without the names", ears.read(w, sound, "Krita") == "Cough." and w.told == ["Krita", None], w.told)
def hear(use, knows, sure=.99):
    sys.modules["faster_whisper"] = Fake(); sys.modules["faster_whisper.vad"] = Fake(get_vad_model=lambda: lambda x: np.full(len(x) // ears.FRAME, sure))
    parts.NOW = dict(parts.read("no such file.toml"), ears=dict(use=use, device="cpu")); w, got = Whisper(), []
    e = ears.Ears(lambda text, began, ended: got.append(text), w, knows=knows); e.up.wait(5); time.sleep(.1)
    talk = np.concatenate((np.zeros(8000), .2 * np.sin(np.arange(16000) / 5), np.zeros(9600)))
    for i in range(0, len(talk), 512): e.feed((talk[i:i + 512] * 32767).astype(np.int16).tobytes())
    end = time.time() + 5
    while not got and time.time() < end: time.sleep(.01)
    return got, w.told, e.failed
check("the small model gets the names", hear("small", lambda: "Krita, Quokka") == (["Open Krita."], ["Krita, Quokka"], None))
check("but not for a noise, where it might write them down", hear("small", lambda: "Krita, Quokka", .5) == (["Open Krita."], [None], None))
check("the others are left as they were", hear("large", lambda: "Krita") == (["Open Krita."], [None], None))
check("if the names cannot be had, it still hears", hear("small", lambda: 1 / 0) == (["Open Krita."], [None], None))
check("a slow look at the names holds nothing up", hear("small", lambda: time.sleep(9)) == (["Open Krita."], [None], None))
print(f"{good} good, {bad} bad"); sys.exit(bool(bad))
