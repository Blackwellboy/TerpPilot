"""Volume, brightness, music, moving a video and calls, in the words of simulated users: what is done at once, and what is left for the model.

    python lab/users_sound_test.py

No window, no model, no sound. Each phrase that went wrong stands beside others that are nearly the same and have to keep working.
"""
import sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
from types import SimpleNamespace as Fake
import meetings, reflex, system, tunes

bad = []
def check(what, ok, got=""):
    print("ok  " if ok else "BAD ", what, "" if ok else got)
    if not ok: bad.append(what)


class Page:
    at, body = dict(window_id=1), []
    def __init__(self, url="https://x.com/home", label="Home / X"): self.url, self.tabs = url, [dict(id=20, label=label, selected=True, role="TabItem")]
    def tap(self): pass


class Desktop:
    seen, up = {}, False
    def has(self, name): return False
    def running(self, name): return None
    def elsewhere(self, pick, here=None): return None
    def rolling(self): return self.up


desk, X, FILM = Desktop(), Page(), Page("https://www.youtube.com/watch?v=abcdefghijk", "Rainy piano - YouTube")
S = system.System.__new__(system.System); S.kept, S.found = dict(done=[], layouts={}), []; S.host = Fake(); S.match = lambda *a, **k: None
M = meetings.Meetings.__new__(meetings.Meetings); M.where, M.kept = None, []


def asked(text, page=X):
    """Who takes it, as in Host.quick and Pilot.quickly: the add-ons first, then the rules, else nobody, which is the model."""
    if len(reflex.parts(text)) != 1: return "parts", len(reflex.parts(text))
    said = reflex.plain(text)
    for name, who in (("call", M.quick), ("sys", S.quick)):
        if step := who(said, None): return name, {k: v for k, v in step.items() if k != "do"}
    if song := tunes.wish(said): return "tunes", song["what"]
    r = reflex.find(text, page, lambda: page.body, desk)
    return (r.kind, r.value) if r else None


def goes(want, *said, page=X):
    for text in said: check(f"{text!r}: {want}", asked(text, page) == want, asked(text, page))


def by(act, n, **more): return "pc", dict(act=act, by=n, **more)
def to(n, **more): return "pc", dict(act="volume", to=n, **more)


# "volume up ten" made it ten, which is nearly silent
goes(by("louder", 10), "volume up ten", "volume up 10 percent", "Turn the volume up ten.", "turn it up 10", "turn it up by ten", "volume up by ten", "raise the volume by 10 percent")
# "volume up seventy" is up to seventy as often as not, and seventy more would be very loud
goes(None, "volume up seventy", "volume up 70", "volume down 80", "turn it up fifty", "brightness down 70", "brightness up seventy", "turn the volume up at eight", "turn it down at 10")
goes(None, "bring Discord up", "bring Spotify up please", "play Yellow by Coldplay from the start"); goes(("tunes", "from the start by laufey"), "play From the Start by Laufey"); goes(("tunes", "songs from the big chair by tears for fears"), "play Songs from the Big Chair by Tears for Fears"); goes(("tunes", "adele"), "play songs by Adele", "play some songs from Adele"); goes(("sys", dict(act="app", app="Spotify", to="quieter")), "bring Spotify down"); goes(("sys", dict(act="app", app="Spotify", to=30)), "bring Spotify up to 30")
goes(by("louder", 30), "volume up thirty"); goes(by("louder", 60), "increase the volume by 60"); goes(to(70), "volume up to seventy", "volume at seventy", "volume 70"); goes(to(100), "volume up a hundred")
goes(("sys", dict(act="brightness", to="down", by=70)), "brightness down by 70"); goes(("sys", dict(act="brightness", to="up", by=10)), "brightness up ten")
goes(by("quieter", 5), "volume down 5", "turn it down 5 percent", "Could you turn the volume down five percent please?", "lower the volume by five")
goes(by("louder", 10, of="pc"), "turn the pc volume up ten")
goes(to(10), "volume ten", "volume to ten", "volume up to ten", "turn the volume down to ten", "turn it down to 10", "volume at ten", "turn it down to like ten")
goes(to(30), "volume but thirty", "set the volume to 30 percent", "turn the sound to thirty", "lower the volume to thirty", "change the volume to thirty", "turn the volume back up to thirty")
goes(to(30, of="pc"), "set the pc volume to thirty")
goes(to(100), "full volume", "volume to max", "turn it up all the way", "turn the volume all the way up", "turn the volume up to max"); goes(to(50), "half volume", "volume to half"); goes(to(33), "volume to a third")
goes(None, "turn the volume down half", "volume up one hundred and ten")
# a loudspeaker called thirty
goes(to(30), "set the sound to thirty", "Set the sound to 30 percent", "put the sound on thirty", "set the audio to 30", "set the speakers to thirty percent"); goes(to(50), "set the sound to half"); goes(to(100), "set the sound to max")
goes(None, "set the sound to low", "change the sound to something nicer", "put the sound on low"); goes(("pc", "mute"), "mute the sound")
for text, name in {"set the sound to my headphones": "headphones", "switch the sound to the television": "television", "put the sound on my hearing aids": "hearing aids", "switch the sound to speaker 2": "speaker 2"}.items(): goes(("sys", dict(act="output", to=name)), text)
# brightness, the same
goes(("sys", dict(act="brightness", to="up", by=10)), "brightness up ten", "turn the brightness up 10 percent", "raise the brightness by ten")
goes(("sys", dict(act="brightness", to="down", by=20)), "brightness down 20 percent", "lower the brightness by twenty")
goes(("sys", dict(act="brightness", to=10)), "brightness to ten", "brightness ten percent", "turn the brightness down to ten", "turn down the brightness to ten")
goes(("sys", dict(act="brightness", to="down")), "turn the brightness down", "turn down the brightness", "turn down the brightness a bit", "lower the brightness", "dim the screen", "dim my screen a little", "brightness down a bit")
goes(("sys", dict(act="brightness", to="up")), "turn up the brightness", "increase brightness", "turn the brightness up a little"); goes(None, "make the brightness", "dim the lights", "turn the brightness down half")
goes(("sys", dict(act="brightness", to="up")), "Make my screen brighter", "Can you make the monitor a little bit brighter?", "brighten up the screen")
goes(("sys", dict(act="brightness", to="down")), "make the screen a bit dimmer", "make my screen slightly darker", "make the screen less bright", "dim my display")
for text, ok in (("Make the screen brighter in the photo tab", False), ("Make the screen brighter in the photo tab. Bye.", False), ("Make the screen darker on that page", False), ("Make the screen brighter please", True)):
    S.host.asked = text; check(f"{'this screen' if ok else 'not this screen, but what is on it'}: {text}", bool(S.quick(reflex.plain(text), None)) == ok)
del S.host.asked
goes(None, "make it brighter", "make my photo darker", "make the screen in the video brighter", "make the screen brighter by ten percent", "make my screen dimmer at night")
light = Fake(at=40); S.lamps = lambda: [(light.at, 80, lambda v: setattr(light, "at", v))]; note, system.undo.setting = system.undo.setting, lambda *a, **k: None
for step, want in ((dict(to="up", by=10), 48), (dict(to="down", by=20), 32), (dict(to=10), 8), (dict(to="up"), 24)): S.do_brightness(step, None); check(f"brightness {step}: {want} of 80", light.at == want, light.at)
system.undo.setting = note
# what the PC does with it
level = [60]; speaker = Fake(GetMasterVolumeLevelScalar=lambda: level[0] / 100, SetMasterVolumeLevelScalar=lambda x, _: level.__setitem__(0, round(100 * x)), SetMute=lambda *a: None, GetMute=lambda: False)
import pc
real, pc.speaker = pc.speaker, lambda: speaker
for args, want in ((("louder", None, 5), 65), (("quieter", None, 20), 45), (("louder",), 55), (("volume", 30), 30), (("quieter", None, 90), 0)): pc.sound(*args); check(f"the sound after {args}: {want}", level[0] == want, level)
pc.speaker = real
# common ones that needed a model
goes(("pc", "louder"), "make it louder", "a bit louder", "A little louder please.", "make it a bit louder", "turn it up a notch", "raise the volume", "turn the volume back up", "turn up the podcast", "louder", "turn it up a bit", "volume up")
goes(("pc", "quieter"), "lower the volume", "make it quieter", "a bit quieter", "turn it down a little more", "turn it down slightly", "lower the volume a bit", "lower the music", "turn down the music", "quieter")
goes(("pc", "pause"), "turn the music off", "turn off the music", "music off", "switch off the music", "pause the film", "stop the film", "stop the video", "stop the music", "stop my music")
goes(("pc", "mute"), "turn the sound off", "turn off the sound", "sound off", "mute", "mute it"); goes(("pc", "unmute"), "turn the sound back on", "Un-mute.", "unmute it")
goes(("pc", "next"), "skip this song", "skip the song", "play the next song", "play next song", "go to the next song", "next song", "skip this"); goes(("pc", "previous"), "play the previous song", "previous song")
goes(("unfull", None), "turn off full screen", "exit full screen", "stop full screen"); goes(("full", None), "No, full screen.", "full screen")
goes(None, "no full screen", "okay no full screen", "no scrolling", "no mute", "turn the heat up", "make it louder in the video edit", "lower it", "make it bigger", "turn down the offer", "play the last song", "turn the volume up a lot")
goes(("sys", dict(act="app", app="Discord", to="quieter")), "turn down discord", "turn discord down", "turn the discord volume down", "turn down discord a bit"); goes(("sys", dict(act="app", app="Spotify", to=30)), "turn spotify down to 30")
goes(("sys", dict(act="theme", to="light")), "turn dark mode off", "dark mode off", "disable dark mode", "turn off dark mode", "switch off dark mode", "turn light mode on"); goes(("sys", dict(act="theme", to="dark")), "turn dark mode on", "dark mode on", "turn on dark mode", "dark mode")
# one program, and not the whole PC
goes(None, "mute it in Chrome", "volume to thirty in Chrome", "turn it down a bit in Chrome please", "louder in Chrome", "mute this in the browser", "maybe mute it in Chrome")
goes(("sys", dict(act="app", app="Chrome", to="mute")), "mute Chrome"); goes(("scroll", "down"), "scroll down in Chrome")
# calls
goes(("call", dict(act="camera off")), "stop my video", "can you stop my video", "stop my video please", "turn my camera off", "kill my camera", "shut off my camera"); goes(("call", dict(act="camera on")), "start my video")
goes(("call", dict(act="mute")), "go on mute", "mute me"); goes(("pc", "pause"), "pause my video")
for text in ("Turn my camera off and mute.", "camera off and mute", "mute and turn my camera off", "camera on and unmute"): check(f"{text!r} is not the sound of the PC", reflex.parts(text) == [text] and asked(text) is None, (reflex.parts(text), asked(text)))
for text in ("turn my camera off and mute me", "turn my camera off and pause the music", "mute it and open Discord"): check(f"{text!r} is two things", len(reflex.parts(text)) == 2, reflex.parts(text))
# music that is not to play, not now, or no music
for text in ("play some jazz, never mind", "play Wonderwall by Oasis. Never mind.", "play some jazz no wait some blues", "play some jazz, actually no", "play Hello by Adele, no, Lionel Richie", "play some techno, no, house", "play Drake no wait Kendrick on Spotify", "play Yesterday by the Beatles at seven thirty",
             "play Hello by Adele at six", "play Hello by Adele at midnight", "play a song by Oasis later", "play music for dinner at seven", "play Hello by Adele in the morning", "play some bridge", "play some bingo", "play some patience", "play some mahjong", "play Happy by Pharrell at low volume",
             "play Happy by Pharrell on loop", "play the song from the beginning", "play music from the beginning", "play the album from the start", "play the soundtrack from the start"): goes(None, text)
for text, what in {"play Never Mind by Nirvana": "never mind by nirvana", "play No by Meghan Trainor": "no by meghan trainor", "play Wait by Maroon 5": "wait by maroon 5", "play Just a Girl by No Doubt": "just a girl by no doubt", "play Midnight City by M83": "midnight city by m83", "play Low by Flo Rida": "low by flo rida",
                   "play In the Morning by Norah Jones": "in the morning by norah jones", "play Bridge over Troubled Water by Simon and Garfunkel": "bridge over troubled water by simon and garfunkel", "play some jazz": "jazz", "play some hymns": "hymns",
                   "play songs from the nineties": "the nineties", "play the soundtrack from Frozen": "the soundtrack from frozen", "play Fancy by Twice": "fancy by twice"}.items(): check(f"{text!r} is music", (tunes.wish(reflex.plain(text)) or {}).get("what") == what, tunes.wish(reflex.plain(text)))
# in a video
def seek(**to): return "pc", dict(to, act="seek")
goes(seek(to=0), "play the song from the start", "play the video from the start", "start it over", page=FILM)
goes(seek(by=-10), "go back a bit", "skip back", "rewind a bit", "back 10 seconds", "ten seconds back", "go back ten seconds", page=FILM); goes(seek(by=-5), "go back a few seconds", "rewind a few seconds", page=FILM); goes(seek(by=10), "skip ahead a bit", page=FILM)
goes(None, "play it again", "start the video again", page=FILM); goes(("pc", "play"), "play", "play again", "play it", page=FILM); goes(("page", "back"), "go back", "back", page=FILM)
# a page that scrolls by itself, upwards
goes(("roll", ("down", None)), "keep scrolling", "keep scrolling until I tell you to stop", "scroll till I say stop", "carry on scrolling"); goes(("roll", ("down", "slower")), "scroll slowly", "scroll down slowly"); goes(("parts", 2), "keep scrolling and tell me what it says")
desk.rolling = lambda: True
goes(("pace", "slower"), "scroll more slowly", "scroll slowly", "keep scrolling slower", "slower"); goes(("pace", "faster"), "keep scrolling faster"); goes(("roll", (None, None)), "keep scrolling"); goes(("roll", ("up", None)), "keep scrolling up", "scroll up"); goes(("roll", ("down", "slower")), "scroll down slowly")

print(f"\n{len(bad)} wrong" if bad else "\nall right"); sys.exit(bool(bad))
