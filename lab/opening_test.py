"""A slow voice begins a long sentence before it has made all of it. No sound, no window: the voice here only takes its time.    python lab/opening_test.py"""
from here import ROOT
import base64, os, sys, time
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import aloud, speech
good = bad = 0


def check(what, ok, more=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok); ok or print("WRONG", what, more)


LONG = "The biggest order on your screen right now is the one from Theo Lindqvist, and he wants four cable trays by Friday."
cut = lambda text, pace=.008: aloud.opening(text, pace, 25)
check("a slow voice begins with the first half", cut(LONG) == [LONG[:74], LONG[75:]], cut(LONG))
check("a quick voice says it in one go", cut(LONG, .0004) == [LONG] and cut(LONG, 0) == [LONG])
check("a voice too slow to be there in time with the rest does not stop in the middle", cut(LONG, .2) == [LONG])
check("a voice that he has set to talk twice as fast is through with the beginning before the rest is there", aloud.opening(LONG, .05, 25, 45) == [LONG] and len(aloud.opening(LONG, .05, 25, 15)) == 2)
check("not a word or two alone", cut("Okay, I moved the meeting with Priya to Thursday and told everybody in the team about that.") == ["Okay, I moved the meeting with Priya to Thursday and told everybody in the team about that."])
for text in ("Max Verstappen won the season finale in Abu Dhabi on December 6, 2026 with a pass very late in the race.", "It comes to more than a hundred dollars, 1,250 to be exact with all of the taxes in it today."):
    check("a date and a number stay whole", cut(text) == [text], cut(text))
FOLDER = "It is saved in C:\\Users\\you\\Documents\\Projects\\TerpPilot\\data\\voices\\old\\recordings\\march\\notes.txt, and I have closed the editor again, so you can move it."
check("of a long folder only two words are said, so the rest would come too late", cut(FOLDER, .03) == [FOLDER] and len(cut(FOLDER, .02)) == 2, (cut(FOLDER, .03), cut(FOLDER, .02)))
text = "The files are in C:\\Program Files\\Some App, Version Two\\bin and I have opened that folder for you right now."
check("a comma in the name of a folder is no place to breathe", cut(text) == [text], cut(text))
check("nothing is lost", all(" ".join(cut(t)) == t for t in (LONG, "One is here; two is over there on the left side: and three, four and five are somewhere else entirely, I think.")))


class Slow(speech.Reader):
    """Makes a second of sound for 18 letters, and needs 8 ms for each of them."""
    title, least = "slow", 25
    def sound(self, text): time.sleep(.008 * len(text)); return np.full(int(8000 * len(text) / 18), 9000, np.int16), 8000


speech.choose = lambda *a, **k: Slow(); sent, told = [], []
v = speech.LocalVoice(lambda k, d: told.append((k, d)), lambda **m: sent.append((time.perf_counter(), m))); v.start(""); time.sleep(.3)
def says(text, count):
    sent.clear(); start = time.perf_counter(); v.say(text)
    while len([1 for _, m in sent if "wav" in m]) < count and time.perf_counter() < start + 5: time.sleep(.002)
    out = [(t - start, m) for t, m in sent if "wav" in m]
    for _, m in out: v.spoke(m["n"], False); v.spoke(m["n"], True)
    return out


before = says(LONG, 1); after = says(LONG, 2)          # the first time nobody knows yet how slow it is
for _ in range(2):                                      # a busy PC can be late with this one or that one, not three times in a row
    if after and after[0][0] < .8 * before[0][0]: break
    v.pace = 0.0; told.clear(); before = says(LONG, 1); after = says(LONG, 2)
check("one piece, then two", (len(before), len(after)) == (1, 2), (len(before), len(after)))
print(f"  first sound after {1000 * before[0][0]:.0f} ms in one go, {1000 * after[0][0]:.0f} ms with the beginning first")
check("the first sound comes sooner", after[0][0] < .8 * before[0][0], (before[0][0], after[0][0]))
length = (len(base64.b64decode(after[0][1]["wav"])) - 44) / 16000
check("the rest is there before the beginning is over", after[1][0] < after[0][0] + length, (after[1][0], length))
check("what counts as said is the whole sentence", [d["text"] for k, d in told if k == "said" and d["final"]] == [LONG, LONG], told)
check("how fast it talks is measured", 17 < v.quick < 19, v.quick)
sent.clear(); question = "Delete the standing mat order from Priya Nair in the list, and the note about it as well. Should I?"; v.say(question); time.sleep(1.2)
check("a question that waits for his yes is not cut", [s[1] for s in v.saying] == aloud.pieces(question, least=25, whole=True), v.saying)
v.hush(); says(FOLDER, 1); check("a long folder does not make it seem quicker than it is", .007 < v.pace and 17 < v.quick < 19, (v.pace, v.quick))
v.say(question)
v.hush(); check("and he can cut it off", not v.saying and sent[-1][1].get("stop"))
print(f"{good}/{good + bad}"); sys.stdout.flush(); os._exit(bad > 0)
