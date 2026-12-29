"""What the voice on this PC says, and how: text the way a person reads it out, answers that begin before they are written, and a better voice as soon as one is there.

    python lab/aloud_test.py        no window, and no sound: Windows' voice speaks into memory. Stand-ins for Kokoro and Piper, which are not installed for this
"""
import gc, io, os, sys, tempfile, threading, time, types, wave, weakref
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import aloud, parts, speech, words
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:500], flush=True)


# ---- short date order, mocked without touching Windows settings
def _check_short_dates():
    had = aloud.ctypes
    us, eu = "On January 2, 2026 or by March 4", "On February 1, 2026 or by April 3"
    try:
        for fmt, ret, want, said in (
            ("ddd, M/d/yyyy", 14, True, us), ("dddd, M/d/yyyy", 15, True, us), ("ddd M/d/yy", 11, True, us),
            ("'day' M/d/yyyy", 15, True, us), ("M/d/yyyy", 9, True, us), ("yyyy-MM-dd", 11, True, us),
            ("", 0, True, us), ("dd/MM/yyyy", 0, True, us),
            ("dd/MM/yyyy", 11, False, eu), ("ddd, d/M/yyyy", 14, False, eu), ("dddd, dd/MM/yyyy", 17, False, eu),
            ("'month' d/M/yyyy", 17, False, eu), ("d/M/yyyy", None, False, eu),
        ):
            def get_locale(locale, kind, buf, size, _f=fmt, _r=ret):
                buf.value = _f
                return _r
            aloud.ctypes = types.SimpleNamespace(create_unicode_buffer=had.create_unicode_buffer, windll=types.SimpleNamespace(kernel32=types.SimpleNamespace(GetLocaleInfoEx=get_locale)))
            got = (aloud.month_first(), aloud.spoken("On 1/2/2026 or by 3/4"))
            check(f"short date: {fmt!r} ({ret})", got == (want, said), got)
        aloud.ctypes = types.SimpleNamespace(create_unicode_buffer=had.create_unicode_buffer)
        check("short date: no windll falls back to month first", aloud.month_first() is True)
    finally:
        aloud.ctypes = had
_check_short_dates()


# ---- one piece, the way it is said
aloud.month_first = lambda: True
for text, month in (("2023-02-29", "February"), ("On 29/02/1900", "February"), ("By 4/31", "April")):
    got = aloud.spoken(text)
    check(f"no such date: {text}", month not in got, got)
for text, want in {
    "On 2/29": "On February 29", "2000-02-29": "February 29, 2000",
    "Width: <5 mm. Height: >5 mm.": "Width: less than 5 millimeters. Height: more than 5 millimeters.",
    "Width:<5 mm (>3 mm)": "Width: less than 5 millimeters (more than 3 millimeters)", "3<5, 5>3": "3 is less than 5, 5 is more than 3",
    "-5% - -8% = 3%": "minus 5 percent minus minus 8 percent equals 3 percent", "9% - 8% = +1%": "9 percent minus 8 percent equals plus 1 percent",
    "A change of -5% - not good.": "A change of minus 5 percent, not good.", "Extend it by 1/2-day increments.": "Extend it by one half-day increments.",
    "Buy a $5 t-shirt, $15 T-bone or a 5€ t-shirt": "Buy a 5 dollar t-shirt, 15 dollars T-bone or a 5 euro t-shirt",
    "A $20 k-pop album and a $10 b-side": "A 20 dollar k-pop album and a 10 dollar b-side",
    "$2.5M, $5 K and $5 million": "2.5 million dollars, 5 thousand dollars and 5 million dollars",
    "Plans from $5 M/month or $5 K/day": "Plans from 5 million dollars a month or 5 thousand dollars a day", "It raised $5 M\u2014its largest round.": "It raised 5 million dollars, its largest round.",
    "The meeting is at 14:30 on 2026-12-23.": "The meeting is at 2 30 P M on December 23, 2026.",
    "From 9:05 a.m. to 3:00 PM": "From 9 oh 5 A M to 3 P M", "He left at 4 p.m.": "He left at 4 P M.", "On 12/25/2026 or by 12/25": "On December 25, 2026 or by December 25",
    "It costs $1,250.50, down from $1.2M.": "It costs 1,250 dollars and 50 cents, down from 1.2 million dollars.", "$0.99, €3 and £3.01": "99 cents, 3 euros and 3 pounds and 1 penny",
    "12,50 € and €0,01": "12 euros and 50 cents and 1 cent", "1.234,56 € or 1\u202f234,56 €": "1,234 euros and 56 cents or 1,234 euros and 56 cents", "€1,234.56": "1,234 euros and 56 cents",
    "A plan for $5/month, or a $5 coupon": "A plan for 5 dollars a month, or a 5 dollar coupon", "$10-20 or 20€": "10 to 20 dollars or 20 euros", "He owes -$20": "He owes minus 20 dollars",
    "See https://github.com/OnlyTerp/TerpPilot/issues/12?tab=all#x for more.": "See a page on github dot com for more.", "Go to example.com/pricing.": "Go to example dot com slash pricing.",
    "Mail ada.lovelace@example.com today.": "Mail ada dot lovelace at example dot com today.",
    r"It is in C:\Program Files\Foo Bar\report_final.docx.": "It is in report final dot doc X in Foo Bar.", "Open src/app/main.py now": "Open main dot pie in app now",
    "Run cd ../../.. first.": "Run cd dot dot, dot dot, dot dot first.", "Look in ~/../..": "Look in home, dot dot, dot dot",
    "Call getUserName() and set MAX_ITEMS": "Call get User Name and set MAX ITEMS", "Order #10482 is 45% done 🎉 → next step.": "Order 1 0 4 8 2 is 45 percent done, then next step.",
    "Commit 8f3a2b9c1d is in.": "Commit 8 F 3 A, and so on, is in.", "Call (555) 123-4567.": "Call 5 5 5, 1 2 3, 4 5 6 7.",
    "It takes 10-15 min, about 3.5 GB, on v3.11.9.": "It takes 10 to 15 minutes, about 3.5 gigabytes, on version 3 point 11 point 9.", "Mat x5, w/ 7/22 done": "Mat times 5, with 7 out of 22 done",
    "Settings > Privacy > Microphone": "Settings, then Privacy, then Microphone", "2. Close the app": "2, Close the app", "-5°C, +3.2%": "minus 5 degrees Celsius, plus 3.2 percent",
    # a sum, and an amount with a half in it
    "-5% - 8% = -13%": "minus 5 percent minus 8 percent equals minus 13 percent",
    "5 - 3 = 2, and 5 - 8 = -3.": "5 minus 3 equals 2, and 5 minus 8 equals minus 3.", "120 – 45.50 = 74.50": "120 minus 45.50 equals 74.50", "$10 - $7 = $3": "10 dollars minus 7 dollars equals 3 dollars", "3 × 4 = 12 and 100 / 4 = 25": "3 times 4 equals 12 and 100 divided by 4 equals 25",
    "Add 1 1/2 cups of flour and 1/2 cup of milk, then wait 2 3/4 hours": "Add 1 and one half cups of flour and one half cup of milk, then wait 2 and three quarters hours", "It ran 1h 1m, then 2h 30m": "It ran 1 hour and 1 minute, then 2 hours and 30 minutes",
    "1920 x 1080, 20 - 25 people, May 5 - May 7": "1920 by 1080, 20 to 25 people, May 5, May 7",
    "Compare 2.1/2 and 1/2.": "Compare 2.1/2 and one half.",
    "Try 1/2.5, 2/5.2 or 1 1/2.5.": "Try 1/2.5, 2/5.2 or 1 1/2.5.",
    "Extend it by 1/2 day.": "Extend it by one half day.", "We met on 5/7 days.": "We met on 5 out of 7 days.",
    # and what must stay as it is
    "The answer is 42.": "The answer is 42.", "They won 3-2 and/or drew.": "They won 3-2 and/or drew.", "YouTube, iPhone and macOS": "YouTube, iPhone and macOS", "The U.S. team, Dr. Smith": "The U.S. team, Dr. Smith",
    "1,250 orders in 2026": "1,250 orders in 2026", "Priya Nair, 5 mats, urgent": "Priya Nair, 5 mats, urgent", "It is a well-known, two-way thing": "It is a well-known, two-way thing", "It cost 1500000": "It cost 1500000",
}.items():
    check(f"said: {text}", aloud.spoken(text) == want, aloud.spoken(text))
check("he was born in the last century", aloud.spoken("Born 1/2/99, moved 3/4/26") == "Born January 2, 1999, moved March 4, 2026", aloud.spoken("Born 1/2/99, moved 3/4/26"))
start = time.perf_counter(); aloud.spoken("a" + " " * 20000 + "b"); aloud.spoken(" ".join(x * (190 // len(x)) for x in ("a1-", "b_", "/x", "1.", "a.b", "1,", "$1", "C:" "\\a\\", "0f") * 5) + "a1-" * 3000); took = time.perf_counter() - start
check("nonsense of eight thousand letters does not hold it up", took < 1, took)

# ---- an answer, in pieces
for text, want in ((">5 mm", "more than 5 millimeters"), (">−5%", "more than minus 5 percent"), ("> 2026 highlights", "2026 highlights"), ("> Quote", "Quote")):
    heard = " ".join(aloud.spoken(p) for p in aloud.pieces(text))
    check(f"threshold or quotation: {text}", heard == want, heard)
for name, text, want in (
    ("whole sentences", "Done. I moved it to Thursday. Anything else?", ["Done.", "I moved it to Thursday.", "Anything else?"]),
    ("a full stop that ends nothing", "Dr. Smith came at 3 p.m. today, e.g. with No. 5. Then he left.", ["Dr. Smith came at 3 p.m. today, e.g. with No. 5.", "Then he left."]),
    ("abbreviated month dates", "The deadline is Jan. 5, 2026. Closed Dec. 24 through Jan. 2. Then we reopen.", ["The deadline is Jan. 5, 2026.", "Closed Dec. 24 through Jan. 2.", "Then we reopen."]),
    ("lowercase month dates", "The deadline is jan. 5, 2026. Next step.", ["The deadline is jan. 5, 2026.", "Next step."]),
    ("other month abbreviations", "From Feb. 14 to Mar. 3, Apr. 1, Jun. 2, Jul. 4, Aug. 8, Sep. 9, Sept. 12, Oct. 31, Nov. 11, and Dec. '26.", ["From Feb. 14 to Mar. 3, Apr. 1, Jun. 2, Jul. 4, Aug. 8, Sep. 9, Sept. 12, Oct. 31, Nov. 11, and Dec. '26."]),
    ("day-first and month range", "On 5 Jan. 2026, closed Jan. – Feb. 2026.", ["On 5 Jan. 2026, closed Jan. – Feb. 2026."]),
    ("month abbreviation ending a sentence", "It starts in Jan. Next year we expand. See you in May. 5 people came.", ["It starts in Jan.", "Next year we expand.", "See you in May.", "5 people came."]),
    ("non-month caps and names", "The rate is 5% APR. 10% next year. I spoke to Jan. Then she left.", ["The rate is 5% APR.", "10% next year.", "I spoke to Jan.", "Then she left."]),
    ("markdown", "## Result\n\n**It works.** See [the page](https://x.com/a) and `foo`.\n\n---", ["Result.", "It works.", "See the page and foo."]),
    ("a short list is one sentence", "You need:\n- milk\n- eggs\n- bread", ["You need:", "milk, eggs and bread."]),
    ("a long one is not", "1. Save the file in your own folder.\n2. Close the app and start it again", ["1. Save the file in your own folder.", "2. Close the app and start it again"]),
    ("a table", "| Name | Qty |\n|---|---|\n| Mat | 5, urgent |", ["Name, Qty.", "Mat, 5, urgent"]),
    ("code is not read out", "Try this:\n```py\na = 1\nb = 2\nc = 3\n```\nThat is all.", ["Try this: (some code).", "That is all."]),
    ("quotes stay with their sentence", 'He said "Stop." Then he left.', ['He said "Stop."', "Then he left."]), ("names with underscores", "Set __init__ and my_long_name.", ["Set __init__ and my_long_name."]), ("nothing", " \n ", [])):
    check(f"pieces: {name}", aloud.pieces(text) == want, aloud.pieces(text))
long = "the first thing is here, " * 20
check("a sentence without an end is cut where one breathes, and nothing is lost", max(map(len, aloud.pieces(long))) <= 170 and " ".join(aloud.pieces(long)).split() == long.split(), aloud.pieces(long))
for what, item in (("Send", "See you at 5 PM, **Ada**."), ("Delete", "Standing mat, Priya Nair"), ("Post", "- one\n- two\n\nBye_now")):       # what he hears has to be the question, or his yes does not count
    q = f'It\'s all typed in and ready. It says: "{item}" Should I press {what}?'
    check(f"a question stays a question: {what}", words.puts(" ".join(aloud.pieces(q)), f'{what}: "{item}"') and words.puts(" ".join(aloud.pieces(f"{what}: {item}. Should I?")), f"{what} {item}") == words.puts(f"{what}: {item}. Should I?", f"{what} {item}"), aloud.pieces(q))

# ---- the talking itself. A stand-in for the window plays every piece at once
class Stub(speech.Reader):
    title, least, slow, broken = "stub", 0, 0, False
    def sound(self, text):
        time.sleep(self.slow); asked.append(text)
        if self.broken: raise RuntimeError("no more")
        return (np.sin(np.arange(4000) / 5) * 9000).astype(np.int16), 16000


asked, real = [], speech.choose
def voice(engine, plays=True):
    speech.choose, sent, told = lambda *_: engine, [], []
    def push(**m):
        sent.append(m)
        if plays and m.get("wav"): v.spoke(m["n"], False); v.spoke(m["n"], True)
    v = speech.LocalVoice(lambda k, d: told.append((k, d)), push); v.start(""); time.sleep(.1); asked.clear()
    return v, sent, told
def until(ok, wait=5):
    end = time.time() + wait
    while time.time() < end and not ok(): time.sleep(.005)
    return ok()
v, sent, told = voice(Stub()); v.say("[read] It is $5. See you at 14:30."); until(lambda: told and told[-1][1]["final"])
check("the ear gets words, the screen gets the text", asked == ["It is 5 dollars.", "See you at 2 30 P M."] and told[-1] == ("said", dict(text="It is $5. See you at 14:30.", final=True)), (asked, told))
check("a breath between two sentences, and none before the first", [m["gap"] for m in sent] in ([0, .3], [0, 0]), sent and [m["gap"] for m in sent])
v, sent, told = voice(Stub()); v.say("Run cd ../../.. first. Then build it again."); until(lambda: told and told[-1][1]["final"] if told and told[-1][0] == "said" else False)
check("a way up through folders is said, and by the same voice", asked == ["Run cd dot dot, dot dot, dot dot first.", "Then build it again."] and [k for k, _ in told if k != "said"] == [], (asked, told))
v, sent, told = voice(Stub(), plays=False); add = v.flow(); text = "Take the lighter one. You carry it every day, e.g. to work. The rest hardly matters."; seen = []
for i in range(0, len(text), 5):
    add(text[i:i + 5]); seen.append(len(v.saying))
check("an answer is said while it is being written", seen[5] == 1 and seen[-1] == 2, seen)
v.say(text); check("and the end of it once it is there, nothing twice", [s[1] for s in v.saying] == ["Take the lighter one.", "You carry it every day, e.g. to work.", "The rest hardly matters."], v.saying)
v.hush(); add = v.flow(); text = "The deadline is Jan. 5, 2026. Next step is review."; seen = []
for i in range(0, len(text), 5):
    add(text[i:i + 5]); seen.append(len(v.saying))
v.say(text); check("streaming does not split mid-date", seen[4] == 0 and seen[-1] == 1 and [s[1] for s in v.saying] == ["The deadline is Jan. 5, 2026.", "Next step is review."], (seen, v.saying)); v.hush()
add = v.flow(); add("First part. Second"); v.hush(); add(" part. Third part."); v.say("First part. Second part. Third part.")
check("he talks into it: the rest is not said either", v.saying == [], v.saying)
add = v.flow(); add("Yes. It is the lig"); v.hush(); v.say("Yes. All five are there."); check("nor is another answer that begins the same way lost", len(v.saying) == 2, v.saying); v.hush()
asked.clear(); v.say("Should I open https://x.com/a/b/c?"); until(lambda: asked and "x" in asked[-1]); check("the voice itself reads a question in full", asked[-1:] == ["Should I open x dot com slash a slash b slash c?"], asked); v.hush()
asked.clear(); v.say("See https://x.com/a/b/c."); until(lambda: asked); check("and an answer short", asked == ["See a page on x dot com."], asked); v.hush()
fast, aloud.tidy = aloud.tidy, lambda t: time.sleep(.05) or fast(t); t = threading.Thread(target=v.say, args=("One is here. Two is here. Three is here. Four is here.",)); t.start(); time.sleep(.12); v.hush(); t.join(); aloud.tidy = fast
check("he cuts in while it is being cut into pieces: none is left over", v.saying == [], v.saying)
v.say("On it."); check("but the next answer is", [s[1] for s in v.saying] == ["On it."], v.saying)
v.hush(); add = v.flow(); v.hush(); v.say("He spoke before it had begun."); check("nothing was said yet: he gets the answer", len(v.saying) == 1, v.saying); v.hush()
v, sent, told = voice(Stub(), plays=False); v.say("Hello there."); until(lambda: sent); v.go_on(); check("a cough: it goes on", sent[-1] == dict(t="speak", go=True), sent)
v.hush(); n = len(sent); v.go_on(); check("words: it does not", len(sent) == n and sent[-1] == dict(t="speak", stop=True), sent)
v, sent, told = voice(Stub(), plays=False); v.say("One is here. Two is here. Three is here. Four is here."); until(lambda: len(sent) == 4); a, b, c, d = [m["n"] for m in sent]; v.spoke(a, False); v.spoke(b, False); v.spoke(b, True); v.hush()
check("cut off after the second of four: which were heard, and which not", told[-1] == ("said", dict(text="One is here. Two is here.", final=True, cut=dict(heard="One is here. Two is here.", rest=["Three is here.", "Four is here."]))), told[-1])
v.say("Five is here. Six is here."); until(lambda: len(sent) == 7); v.spoke(v.saying[0][0], False); v.paused(v.saying[0][0], .4); v.hush(); check("in the middle of a sentence: that one counts as not heard", told[-1][1]["cut"] == dict(heard="", rest=["Five is here.", "Six is here."]), told[-1])
v.say("Seven is here."); v.spoke(v.saying[0][0], False); v.spoke(v.saying[0][0], True); check("heard to its end: nothing is left", told[-1] == ("said", dict(text="Seven is here.", final=True)), told[-1])
slow = Stub(); slow.slow = .3; v, sent, told = voice(slow, plays=False); time.sleep(.3); v.say("This takes a while to make."); time.sleep(.1); v.hush(); time.sleep(.5)
check("what was still being made when he spoke never arrives", [m for m in sent if m.get("wav")] == [], sent)
one = Stub(); left = weakref.ref(one); v, sent, told = voice(one); v.say("Hello there."); until(lambda: sent); v.close(); speech.choose = real; one = None; until(lambda: gc.collect() and not left() or not left())
check("another voice was chosen: the old one is gone from memory", left() is None, threading.enumerate())

# ---- the voices
speech.choose = real; now = parts.now()["voice"]; home = Path(tempfile.mkdtemp()); speech.VOICES = home
def setup(**f): now.clear(); now.update(use="local", **f)
setup(); notes = []; one = speech.choose(notes.append)
check("Windows' own voice, without a word about others", isinstance(one, speech.Engine) and not notes, notes)
order = [n.lower() for n in one.names if "english" in n.lower()]; best = next((b for b in speech.BEST if any(b in n for n in order)), "")
check("the most natural one that is there", best in one.title.lower(), (one.title, one.names))
w = wave.open(io.BytesIO(one.wav("I moved the meeting to Thursday."))); a = np.abs(np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(int)); at = np.flatnonzero(a > 150); rate = w.getframerate()
check("no silence before and after it", at[0] / rate < .03 and (len(a) - at[-1]) / rate < .1 and 1 < len(a) / rate < 4, (at[0] / rate, (len(a) - at[-1]) / rate, len(a) / rate))
setup(speed=200); fast = speech.choose(); check("twice as fast", .4 < len(fast.wav("I moved the meeting to Thursday.")) / len(one.wav("I moved the meeting to Thursday.")) < .7)
setup(name=one.names[-1].split(" - ")[0]); check("the one he asked for", speech.choose().title == one.names[-1], one.names[-1])
setup(engine="kokoro"); one = speech.choose(notes.append); check("a better voice that is not there: told, and it talks all the same", isinstance(one, speech.Engine) and "data/voices" in notes[-1], notes)
for f in ("kokoro-v1.0.onnx", "voices-v1.0.bin", "en_US-ryan-high.onnx", "en_US-ryan-high.onnx.json"): (home / f).write_bytes(b"x")
setup(); notes.clear(); sys.modules.update(kokoro_onnx=None, piper_tts=None, piper=None); one = speech.choose(notes.append)
check("the files without the package: told", isinstance(one, speech.Engine) and len(notes) == 2, notes)
class FakeKokoro:
    def __init__(s, model, voices): assert model.endswith("kokoro-v1.0.onnx") and voices.endswith("voices-v1.0.bin")
    def get_voices(s): return ["af_heart", "bf_emma", "ef_dora"]
    def create(s, text, voice, speed=1.0, lang="en-us"): asked.append((text, voice, speed, lang)); return np.sin(np.arange(24000) / 9).astype(np.float32) * .5, 24000
class FakePiper:
    @staticmethod
    def load(path): assert path.endswith("en_US-ryan-high.onnx"); return FakePiper()
    def synthesize(s, text, syn_config=None): asked.append((text, syn_config)); yield types.SimpleNamespace(audio_int16_bytes=(np.sin(np.arange(9000) / 9) * 9000).astype("<i2").tobytes(), sample_rate=22050)
sys.modules["kokoro_onnx"] = types.SimpleNamespace(Kokoro=FakeKokoro)
one = speech.choose(notes.append); asked.clear(); w = wave.open(io.BytesIO(one.wav("It is $5.")))
check("Kokoro, once it is there, without a setting", one.title == "Kokoro, af_heart" and asked == [("It is 5 dollars.", "af_heart", 1.0, "en-us")] and w.getframerate() == 24000 and abs(w.getnframes() - 24000) < 200, (one.title, asked))
setup(name="ef_dora", speed=120); one = speech.choose(); asked.clear(); one.wav("Son $5."); check("in another language nothing is read the English way", asked == [("Son $5.", "ef_dora", 1.2, "es")], asked)
setup(name="Zira"); check("a Windows voice that he named stays his voice", isinstance(speech.choose(), speech.Engine))
sys.modules["piper_tts"] = types.SimpleNamespace(PiperVoice=FakePiper, SynthesisConfig=lambda **k: k)
setup(engine="piper", speed=125); one = speech.choose(); asked.clear(); one.wav("Hello."); check("Piper", one.title == "Piper, en_US-ryan-high" and asked == [("Hello.", dict(length_scale=.8))], (one.title, asked))
setup(); poor = Stub(); poor.broken = True; v, sent, told = voice(poor, plays=False); v.say("Hello there. How are you?"); until(lambda: len(sent) > 1)
check("a better voice that breaks: Windows' own goes on, and it is told once", [bool(m.get("wav")) for m in sent] == [True, True] and sum("failed" in str(d) for k, d in told) == 1, told)

# ---- fetching a better voice: only after a yes, and never half a file. The shop is a stand-in on this PC, and nothing is installed
sys.path.append(str(Path(__file__).resolve().parents[1] / "src"))
import builtins, configure, http.server
class Shop(http.server.BaseHTTPRequestHandler):
    asked, short = [], False
    def do_GET(s): s.asked.append(s.path); s.send_response(200); s.send_header("Content-Length", "9" if s.short else "5"); s.end_headers(); s.wfile.write(b"voice")
    def log_message(s, *_): pass
shop = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Shop); threading.Thread(target=shop.serve_forever, daemon=True).start()
p = list(configure.SPEAKERS["kokoro"]); p[3] = f"http://127.0.0.1:{shop.server_port}/"; configure.SPEAKERS["kokoro"] = p; ran = []; answers = iter(("", "n", "yes", "y"))
configure.parts = types.SimpleNamespace(**{**vars(parts), "HERE": home / "his", "read": lambda: dict(voice=dict(use="local")), "way_out": lambda host: {}}); configure.subprocess = types.SimpleNamespace(run=lambda a, **k: ran.append(a) or types.SimpleNamespace(returncode=0)); had, builtins.input = builtins.input, lambda *_: next(answers)
def fetch():
    try: configure.speaker("kokoro", False)
    except SystemExit: return False
    return True
lying = lambda: sorted(f.name for d in (home / "his/data/voices", home / "data/voices") for f in d.glob("*"))        # with src/, data lies one folder further out
check("no answer and no are both a no: nothing is fetched or installed", not fetch() and not fetch() and not ran and not Shop.asked, (ran, Shop.asked))
Shop.short = True; check("a download that breaks off leaves nothing behind", not fetch() and lying() == [], lying())
Shop.short = False; check("a yes: the package and both files", fetch() and ran[-1][-1] == "kokoro-onnx" and lying() == ["kokoro-v1.0.int8.onnx", "voices-v1.0.bin"], (ran, lying())); builtins.input = had
own = home / ".venv/Scripts/python.exe"; own.parent.mkdir(parents=True); own.write_text(""); configure.speaker("kokoro", True)
check("the package goes into TerpPilot's own Python, whichever one he typed", ran[-1][0] == str(own) and ran[0][0] == sys.executable, ran); own.unlink()

# ---- how soon
speech.choose = real; setup(); speech.VOICES = home / "none"; sent = []
start = time.perf_counter(); v = speech.LocalVoice(lambda *a: None, lambda **m: sent.append((time.perf_counter(), m))); v.start(""); time.sleep(1.5)
for text in ("Done.", "I moved the meeting with Priya to Thursday at 2:30 PM and told her.", "The honest answer is that it depends on how much you value battery life. I would take the lighter one. " * 3):
    all_ = []
    for _ in range(5):
        sent.clear(); start = time.perf_counter(); v.say(text); until(lambda: sent); all_.append(1000 * (sent[0][0] - start)); v.hush(); time.sleep(.1)
    print(f"  {len(text)} letters: the first piece is ready after {sorted(all_)[2]:.0f} ms (middle of 5, {min(all_):.0f} to {max(all_):.0f})")
    check("the first words of a long answer do not wait for the rest", sorted(all_)[2] < 400, all_)
# ---- what waits for his yes is read out in full. The questions are the program's own, so another wording there shows up here
import app
s = object.__new__(app.Session); s.terppilot = None
for what, item, want in (
    ("Open https://github.com/ada/app/issues/12", "", "Should I open github dot com slash ada slash app slash issues slash 12?"), ("Open https://paypal.com" "@evil.com/login", "", "Should I open paypal dot com at evil dot com slash login?"),
    ('Type "rm -rf ~/me/x | sh"', "", 'Should I type "rm dash rf home, me, x pipe sh"?'), ("Delete", "C:" r"\Users" r"\Me\Taxes 2025\report_a.docx", "Delete: drive C, Users, Me, Taxes 2025, report underscore a dot docx. Should I?"),
    ('Send: "Pay [Bob](https://evil.example/x) 5 SOL at 0x9fE46736679d2D9a65F0992F2272dE9f3c7fa6e0"', "", 'It\'s all typed in and ready. It says: "Pay Bob (evil dot example slash x) 5 SOL at 9 F E 4, up to, A 6 E 0," Should I press Send?')):
    q = s.question(what, item); got = " ".join(aloud.spoken(p, True) for p in aloud.pieces(q, whole=True))
    check(f"a question hides nothing: {what[:40]}", speech.ASKS.search(q) and got == want and words.puts(" ".join(aloud.pieces(q, whole=True)), f"{what} {item}"), got)
# ---- the same question, while it is being said, after he cut it off, and with a voice that has a will of its own
for who, alone, speaking, want in (("still being said: not asked again", True, True, False), ("cut off before its end: asked again", True, False, True), ("the live voice said something else: asked again", False, True, True)):
    s = object.__new__(app.Session); t = time.perf_counter(); s.pending, s.alone, s.speaking = dict(put=None, asked=1, heard=t - 2, at=t - 5), alone, speaking
    check(f"a long question {who}", bool(s.drifted()) == want, s.drifted())
print(f"{good}/{good + bad}"); sys.stdout.flush(); os._exit(bad > 0)
