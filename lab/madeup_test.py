"""What a speech model writes for breath, music and quiet is nothing, and what he says is never taken for that.

    python lab/madeup_test.py        no sound, no model, no window. Seconds
"""
import sys, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parent.parent / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import ears, words

good = []
def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else seen, flush=True)

MADE_UP = """Thank you.|you|you you you|Thank you. Thank you. Thank you.|Thanks for watching, and I'll see you next time.|Thank you all for watching. Bye-bye.|See you in the next video.|I’ll see you next time.|Please subscribe to my channel.|Don't forget to like, comment and subscribe!|I hope you enjoyed this video. Thanks for watching!
Subtitles by the Amara.org community|Subs by www.zeoranger.co.uk|Transcription by CastingWords|Transcription by ESO. Translation by —|Sous-titres réalisés para la communauté d'Amara.org|Untertitel im Auftrag des ZDF für funk, 2017|Субтитры сделал DimaTorzok|Продолжение следует...|ご視聴ありがとうございました|MBC 뉴스 이덕영입니다.
[Music]|(upbeat music) (music continues)|[BLANK_AUDIO]|(sighs)|*coughs*|(clears throat)|[no audio]|(speaking in foreign language)|[Music] Thank you.|♪|♪ Music ♪|♪ Oh, open your eyes ♪|...""".replace("\n", "|").split("|")
HIS = """Stop.|(stop)|♪ Stop ♪|No. No. No. No.|No, thank you.|Yes, thank you.|Thank you, stop.|Thanks, bye.|See you next time, bye.|I'll see you next time. Bye.|Okay thank you, now open YouTube.|Say thank you to Karen.|Type thanks for watching.|Thanks for watching. Open YouTube.|You there?|Are you there?|You do it.|You pick.
Subscribe to this channel.|Please subscribe to this channel.|Like and subscribe.|Don't forget to subscribe me to the newsletter.|Subtitles on.|Subtitles by default please.|Captions by Friday please.|Translated by Sam|Open amara.org.|Subtitles by the Amara.org community. Stop.|Music.|Silence.|Applause.|(Delete it)|(silence the phone)|Click on (music).|Put (laughs) after his name.|Next, next, next, next.|Undo. Undo. Undo. Undo. Undo.|C++|50%
Delete everything. (except music)|Delete them all. [except the silent videos]|(Do not send the music) Send the photos.|(don't play music)|(please pause the music)|(Can you stop the music?)|(click save)|(silence notifications)|♪ Pause the music ♪|♪ Don't send it ♪|Subtitles by the Amara.org community. No, don't|Transcribed by otter.ai, delete it.|Translation by Amara.""".replace("\n", "|").split("|")
bad = [(t, ears.clean(t)) for t in MADE_UP if ears.clean(t)]; check("made up out of nothing", not bad, bad)
bad = [(t, ears.clean(t)) for t in HIS if ears.clean(t) != words.names(t)]; check("his own words stay as they are", not bad, bad)


def reads(seconds, *rows):
    """What is left of these parts: the words, how likely it was quiet, how sure the model is."""
    found = [Fake(text=t, no_speech_prob=q, avg_logprob=s, tokens=[]) for t, q, s in rows]
    return ears.read(Fake(transcribe=lambda *a, **k: (iter(found), None)), np.zeros(int(seconds * ears.RATE), np.float32))

for name, want, seconds, *rows in (
        ("quiet before his words", "Open YouTube.", 9, (" [Music]", .9, -1.4), (" Open YouTube.", .02, -.2)), ("quiet behind them", "Open YouTube.", 9, (" Open YouTube.", .02, -.2), (" Thanks for watching!", .9, -.4)),
        ("a \"Do not\" that was hardly heard stays with what it is about", "Do not send it.", 9, (" Do not", .7, -.4), (" send it.", .02, -.2)), ("one unsure part makes all of it unsure", "", 9, (" Do not", .01, -.2), (" send it.", .02, -1.5)),
        ("all of it quiet", "", 9, (" Go on.", .9, -.2), (" Okay.", .8, -.2)), ("no yes out of the quiet", "", 9, (" Yes.", .9, -.2), (" Um.", .1, -.2)), ("nor next to music", "", 9, (" [Music]", .9, -.4), (" Yes, do it.", .02, -.2)), ("     or with it", "[Music] Yes, do it.", 2, (" [Music] Yes, do it.", .02, -.2)), ("a stop next to it", "Stop.", 2, (" [Music] Stop.", .02, -.2)), ("but a stop", "Stop. Um.", 9, (" Stop.", .9, -.2), (" Um.", .1, -.2)), ("and a no", "Don't do it.", 9, (" Don't", .02, -.2), (" do it.", .9, -.2)),
        ("he meant the thanks", "Open YouTube. Thank you.", 9, (" Open YouTube.", .02, -.2), (" Thank you.", .02, -.2)), ("a sigh first", "Open YouTube.", 2, (" (sighs) Open YouTube.", .1, -.3)), ("music behind", "Open YouTube.", 2, (" Open YouTube. [Music]", .1, -.3)),
        ("a yes with quiet behind it is no less than it was", "Yes. Thank you.", 9, (" Yes.", .02, -.2), (" Thank you.", .9, -.4)), ("a no over and over is one", "don't send it", 1, (" Don't send it." * 10, .1, -.05)),
        ("the same words over and over", "", 1.5, (" I'm going to" * 60, .1, -.05)), ("no yes out of that", "", 1, (" Yes, do it." * 40, .1, -.05)), ("no order either", "", 2, (" Delete the" + " file" * 100, .1, -.05)), ("a stop still counts", "stop", 1, (" Stop." * 80, .1, -.05)),
        ("he can say no very fast", " ".join(["No"] * 9), 1.5, (" No" * 9, .1, -.1)), ("or one thing often", " ".join(["Scroll down."] * 8), 6, (" Scroll down." * 8, .1, -.1))):
    r = reads(seconds, *rows); check(name, r == want, r)

import dictate
def types(*rows):
    found = [Fake(text=t, no_speech_prob=q, avg_logprob=s, tokens=[]) for t, q, s in rows]
    return dictate.hear(Fake(transcribe=lambda *a, **k: (iter(found), None)), np.zeros(9 * ears.RATE, np.float32))
for name, want, *rows in (("a \"Do not\" in the quiet", "Do not send it.", (" Do not", .7, -.4), (" send it.", .02, -.2)), ("one it is not sure of", "I do not agree.", (" I do not", .1, -1.2), (" agree.", .02, -.2)), ("the first half of a sentence", "We could meet on Friday.", (" We could", .7, -.4), (" meet on Friday.", .02, -.2)),
                          ("but not what the quiet made up", "See you Friday.", (" See you Friday.", .02, -.2), (" Thank you.", .9, -.4)), ("nor a sentence out of it", "See you Friday.", (" I'm going to go.", .9, -.4), (" See you Friday.", .02, -.2)), ("and all of it quiet is nothing", "", (" Do not", .9, -.4), (" go.", .9, -.4))):
    r = types(*rows); check(f"dictated: {name}", r == want, r)
check("subtitles of his own video keep its end", not ears.unsaid(" Thanks for watching, see you in the next one!", .05) and ears.unsaid(" Thanks for watching!", .6) and ears.unsaid(" [Music]", .05))

def takes(text):
    start = time.perf_counter(); ears.real(text); ears.NOTHING.fullmatch(text); return time.perf_counter() - start

slow = [(t[:20], takes(t)) for t in ("thank you and " * 215 + "x", "(music music) " * 215 + "x", "Subtitles by www.x.com " * 130 + "x", "If you enjoyed this video, " * 110, "(" * 3000, "[music" * 500, "\u266a " * 1500 + "x", "!" * 3000 + "x", "(music but " * 270, "Subtitles by www." + "x." * 1500, "(silence " * 330) if takes(t) > .5]; check("long talk costs no time", not slow, slow)

print(f"{sum(good)} of {len(good)}", "madeup: all good" if all(good) else "good"); sys.exit(not all(good))
