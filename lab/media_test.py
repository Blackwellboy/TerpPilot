"""media.py: cutting, vertical, subtitles, smaller, gif, sound, joining, zip, rename, copy. Everything on clips made here.

    python lab/media_test.py             all of it, in the temp folder, terppilot-lab/media/run
    python lab/media_test.py plan        only what the planner writes for a dozen of his sentences (needs the claude CLI)
    python lab/media_test.py one vertical   a single group

The clips: Windows' own voice reading known sentences with known pauses, over a made-up screen, with the NASA portrait that comes with scikit-image as the face.
"""
from here import LAB, ROOT, SCRATCH
import json, os, re, shutil, subprocess, sys, threading, time, types, zipfile
from pathlib import Path
from unittest import mock
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import media, pc
ROOT = Path(SCRATCH + "/media"); CLIPS, RUN = ROOT / "clips", ROOT / "run"
good, slow = [], []
def check(name, f, limit=None):
    s = time.perf_counter()
    try: ok, why = f(), ""
    except Exception as e: ok, why = False, repr(e)[:400]
    ms = 1000 * (time.perf_counter() - s); good.append(bool(ok))
    if limit and ms > limit: slow.append(name)
    print("PASS" if ok else "FAIL", f"{name:62}{ms:8.0f} ms", why, "" if ok or why else repr(ok)[:300], flush=True); return ok
def refuses(f, says=""):
    try: f()
    except pc.Trouble as e: return says in str(e) or print("   it said:", e)
    print("   it did not refuse")
def ff(*a): subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, a)], check=True)

SAID = [("Hey guys, today we are looking at the new voice assistant for Windows, and it is honestly pretty wild.", 2.0), ("It can open apps, search the web, and draw on the screen while you talk.", 3.0),
        ("Let me show you how it works.", 1.5), ("First I open the browser, then I ask it to find the settings page.", 2.5), ("That is all you need to know. Thanks for watching.", 1.0)]
def speak(rows, out):
    """Windows' own voice, into a file."""
    ssml = "<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='en-US'>" + "".join(f"{t}<break time='{int(p * 1000)}ms'/>" for t, p in rows) + "</speak>"
    subprocess.run(["powershell", "-NoProfile", "-Command", f"Add-Type -AssemblyName System.Speech;$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;$s.SetOutputToWaveFile('{out}');$s.SpeakSsml(\"{ssml}\");$s.Dispose()"], check=True, creationflags=media.NOWINDOW)
def clips():
    """talk.wav, then three recordings: a webcam box over a screen, his face as the whole shot, and only a screen."""
    if (CLIPS / "only screen.mp4").exists(): return
    from PIL import Image, ImageDraw, ImageFont
    from skimage import data
    CLIPS.mkdir(parents=True, exist_ok=True)
    speak(SAID, CLIPS / "raw.wav")
    ff("-i", CLIPS / "raw.wav", "-f", "lavfi", "-i", "anoisesrc=a=0.002:c=pink:r=48000", "-filter_complex", "[0:a]aresample=48000[a];[a][1:a]amix=inputs=2:duration=first:normalize=0,aformat=channel_layouts=stereo[o]", "-map", "[o]", CLIPS / "talk.wav")
    font = lambda n: ImageFont.truetype("C:/Windows/Fonts/consola.ttf", n)
    for k in range(3):                      # a code editor in which something changes, more on the left than on the right
        im = Image.new("RGB", (1920, 1080), "#1e1f26"); d = ImageDraw.Draw(im)
        d.rectangle((0, 0, 260, 1080), fill="#16171c"); d.rectangle((0, 0, 1920, 44), fill="#2a2c36")
        for n in range(24): d.text((24, 70 + 38 * n), f"file_{n}.py", font=font(20), fill="#8890a0")
        for n in range(26 - 6 * (k == 1)): d.text((300, 70 + 38 * n), f"{n + 1:3}  def step_{n + k * 7}(self, value): return self.box[{n * k}] + value", font=font(24), fill=["#c8d0e0", "#a0d8a0", "#e0c090"][(n + k) % 3])
        im.save(CLIPS / f"screen{k}.png")
    face = Image.fromarray(data.astronaut())        # 512 x 512, her face at about 225, 110
    room = Image.new("RGB", (1500, 512), "#46505c"); room.paste(face, (500, 0)); room.crop((500 - 199, 0, 500 - 199 + 910, 512)).save(CLIPS / "cam.png")
    big = Image.new("RGB", (3200, 1080), "#46505c"); big.paste(face.resize((1080, 1080), Image.LANCZOS), (1060, 0)); big.save(CLIPS / "room.png")
    enc = ["-c:v", "h264_nvenc", "-preset", "p4", "-b:v", "20M", "-g", "250", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest"]
    shot = [x for k in range(3) for x in ("-loop", "1", "-framerate", "60", "-t", "3", "-i", CLIPS / f"screen{k}.png")]
    screen = "[0:v][1:v][2:v]concat=n=3:v=1:a=0,loop=loop=20:size=540:start=0,setpts=N/60/TB"
    ff(*shot, "-loop", "1", "-framerate", "60", "-i", CLIPS / "cam.png", "-i", CLIPS / "talk.wav", "-filter_complex",
       screen + "[s];[3:v]scale=520:-1,crop=480:270:'20+14*sin(t*1.3)':'6+5*sin(t*2)',noise=alls=6:allf=t[c];[s][c]overlay=1920-480-24:1080-270-24[v]", "-map", "[v]", "-map", "4:a", *enc, CLIPS / "webcam box.mp4")
    ff("-loop", "1", "-framerate", "60", "-i", CLIPS / "room.png", "-i", CLIPS / "talk.wav", "-filter_complex",      # she sits still, at 8 s moves 420 to the left, at 16 s 700 to the right
       "[0:v]crop=1920:1080:'620+8*sin(t*2)+420*clip((t-8)/1.2,0,1)-700*clip((t-16)/1.5,0,1)':0,noise=alls=5:allf=t[v]", "-map", "[v]", "-map", "1:a", *enc, CLIPS / "face cam.mp4")
    ff(*shot, "-i", CLIPS / "talk.wav", "-filter_complex", screen + "[v]", "-map", "[v]", "-map", "3:a", *enc, CLIPS / "only screen.mp4")

STORY = [("Hello everybody and welcome back. Let me just check that the sound is on. Okay, I think it is.", 1.2), ("Two years ago I lost every photo I had. My laptop fell off a train seat and the only backup was on the same laptop.", .5), ("It took one evening to set up a second copy, and I have not lost a file since.", 2.5),
         ("Let me close this window. Sorry about that. One moment please.", 2.0), ("Here is the trick nobody tells you about long passwords. Four ordinary words are stronger than eight strange letters.", .6), ("A machine needs centuries to guess them, and you can remember them after one day.", 2.2),
         ("Where was I. Right, the next thing on my list.", 1.8), ("The best keyboard I ever bought cost eleven dollars at a flea market.", 1.6), ("I cleaned it with a toothbrush, and three years later I still type every line of code on it.", 1.5), ("That is all for today. Thanks for watching and see you next week.", 1.0)]
def story():
    """A minute and a half with three things worth a clip and talk nobody needs between them."""
    if not (CLIPS / "story.mp4").exists():
        speak(STORY, CLIPS / "story raw.wav"); ff("-stream_loop", "9", "-i", CLIPS / "webcam box.mp4", "-i", CLIPS / "story raw.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-ar", "48000", "-shortest", CLIPS / "story.mp4")
    shutil.copy(CLIPS / "story.mp4", RUN / "obs"); return RUN / "obs/story.mp4"

class Fixed:
    """A brain with one answer."""
    def __init__(s, *rows): s.text, s.asked = "\n".join(r if isinstance(r, str) else json.dumps(dict(zip(("from", "to", "title", "score"), r))) for r in rows), []
    def ask(s, text, *a): s.asked.append(text); return dict(text=s.text)

class Host:
    """What host.py gives, and nothing more."""
    def __init__(s): s.data, s.said, s.told, s.cards, s.yes, s.asked, s.mind, s.s = RUN / "data", "", [], [], True, [], None, types.SimpleNamespace(from_phone=lambda: False); s.data.mkdir(parents=True, exist_ok=True)
    def push(s, **m): s.cards.append(m)
    def say(s, t): s.told.append(t); print("     says:", t)
    def log(s, kind, **d): d and "stopped" not in str(d) and print("     log:", str(d)[:400])
    def approve(s, what, item=""): s.asked.append((what, item)); return s.yes() if callable(s.yes) else s.yes
    def brain(s, kind): return s.mind
class Files:
    def __init__(s): s.dirty, s.places = set(), dict(recordings=[RUN / "obs"])
    def find(s, *a): return [], 0, []
    def where(s, name): raise pc.Trouble(f"I do not know a folder {name!r}")
ONLY = sys.argv[2] if sys.argv[1:2] == ["one"] else ""
group = lambda name: not ONLY or ONLY == name
def fresh():
    shutil.rmtree(RUN, ignore_errors=True); (RUN / "obs").mkdir(parents=True); (RUN / "edited").mkdir()
    for n, f in enumerate(("only screen", "face cam", "webcam box")):
        shutil.copy(CLIPS / f"{f}.mp4", RUN / "obs"); os.utime(RUN / "obs" / f"{f}.mp4", (time.time() - 300 + n, time.time() - 300 + n))
    h = Host(); h.system = types.SimpleNamespace(found=[], fresh=0, files=Files()); h.system.whole = lambda: h.system.found
    m = media.Media(h, RUN / "obs"); m.marked = lambda w: ([], None)        # never looks at his own folder windows
    return h, m
def wait(m, seconds=240):
    for j in list(m.jobs): assert j.over.wait(seconds), "it did not end"
    return m.jobs[-1]
def made(m, step, seconds=240):
    """Do it, wait for it, and what came out."""
    s = time.perf_counter(); back = m.serve(step); ms = 1000 * (time.perf_counter() - s)
    j = wait(m, seconds); assert j.state == "done", (j.state, j.result)
    i = media.probe(j.files[0]) if j.files[0].suffix not in (".zip", ".png") else {}
    print(f"     {j.files[0].name}  answered in {ms:.0f} ms ({back}), done in {j.ended - j.begun:.1f} s, {i.get('seconds', 0):.2f} s, {i.get('w')}x{i.get('h')}, {i.get('size', 0) / 1e6:.1f} MB"); return i
def near(a, b, by=.12): return abs(a - b) <= by
def see(path, at, name): ff("-ss", at, "-i", path, "-frames:v", "1", "-update", "1", ROOT / "see" / f"{name}.png")
def loud(path, a, b):
    import numpy as np
    x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True).stdout, np.int16).astype(float) / 32768
    return 20 * np.log10(np.sqrt((x[int(a * 16000):int(b * 16000)] ** 2).mean()) + 1e-6)

def planner():
    """What the real planner writes. A list of (his words, what must be in the step, what must not)."""
    import host, pilot
    names = {n: v for n, v in host.ADDONS.items()}
    import importlib, inspect
    parts = [inspect.cleandoc(getattr(importlib.import_module(n), c).PROMPT) for n, c in names.items() if n != "media"] + [inspect.cleandoc(media.Media.PROMPT)]
    fits = ["- " + line for need, line in host.FITS]
    system = pilot.SYSTEM + pilot.DESK + "".join("\n\n" + p for p in parts + ["Which step fits:\n" + "\n".join(fits)])
    window = '\n\nCurrent window: "2026-12-22 04-22-10 - YouTube Studio - Google Chrome"\n[1] button "Create"\n[2] link "Dashboard"\n[3] link "Content"\n\nOpen windows:\n1. YouTube Studio - Google Chrome (current)\n2. obs - File Explorer\n3. OBS 32.0\n\nHis newest recording: 2026-12-22 04-22-10.mp4\n'
    folder = window.replace('"2026-12-22 04-22-10 - YouTube Studio - Google Chrome"\n[1] button "Create"\n[2] link "Dashboard"\n[3] link "Content"', '"takes - File Explorer"\n[1] item "a.mp4"\n[2] item "b.mp4"\n[3] item "c.mp4"').replace("(current)", "").replace("obs - File Explorer", "takes - File Explorer (current)")
    want = [
        ("cut the first ten seconds off that recording", dict(act="edit", first=10), "from to vertical"),
        ("trim it to the part from 1:20 to 2:05", {"act": "edit", "from": "1:20", "to": "2:05"}, "first last"),
        ("cut out the silent parts", dict(act="edit", silence=True), "cut first"),
        ("make it vertical for shorts, keep my face in it", dict(act="edit", vertical=True), "subtitles silence small"),
        ("put subtitles on it, small and white", dict(act="edit", subtitles=True), "vertical small"),
        ("trim ten seconds off the end, make it vertical and add subtitles", dict(act="edit", last=10, vertical=True, subtitles=True), "first"),
        ("make it smaller so I can post it", dict(act="edit", small=True), "vertical"),
        ("get that under ten megabytes for Discord", dict(act="edit", mb=10), "vertical"),
        ("turn the bit from 12 to 18 seconds into a gif", {"act": "edit", "as": "gif"}, "vertical"),
        ("just give me the audio of that recording", {"act": "edit", "as": "mp3"}, "vertical"),
        ("speed it up by half", dict(act="edit", speed=1.5), "vertical"),
        ("put intro take and demo raw together", dict(act="edit", file=["intro take", "demo raw"]), "vertical"),
        ("grab a frame for the thumbnail", dict(act="frame"), "at"),
        ("how long is it", dict(act="info"), ""),
        ("rename all these to clip 1, clip 2 and so on", dict(act="rename"), ""),
        ("copy it to my edited folder and call it demo raw", dict(act="copy", to="edited", name="demo raw"), ""),
        ("zip this folder up", dict(act="zip"), ""),
        ("chop out the bit between 1:10 and 1:25 and make it one and a half times as fast", dict(act="edit", speed=1.5), "from to first"),
        ("can you make a version of that for tiktok with captions and no dead air", dict(act="edit", vertical=True, subtitles=True, silence=True), "file"),
        ("take the original recording again and just keep the last 30 seconds", {"act": "edit", "file": "recording", "from": "-30"}, "last"),
        ("put the old names back", dict(act="undo"), ""),
        ("wait stop making that video", dict(act="stop"), ""),
        ("find the three best moments in that recording and turn them into shorts with captions", dict(act="clips", count=3, vertical=True, subtitles=True), "go only"),
        ("just do the first and the third one", dict(act="clips", only=[1, 3]), "")]
    planned = window + 'Clips planned from 2026-12-22 04-22-10.mp4, not made yet: 1. "The lost photos" 0:09 to 0:23; 2. "Passwords made of words" 0:34 to 0:48; 3. "The best keyboard" 0:56 to 1:08\n'
    from brain import DEFAULT, ClaudeBrain
    b = ClaudeBrain(DEFAULT, system); print("words in PROMPT:", len(inspect.cleandoc(media.Media.PROMPT).split())); took = []
    for said, must, never in want:
        r = b.ask(f"Goal: {said}\n{planned if 'third one' in said else window if not re.search('these|folder up|names', said) else folder}"); took.append(r["first"]); steps = []
        for x in r["text"].splitlines():
            try: steps.append(json.loads(x))
            except ValueError: pass
        same = lambda a, v: str(a).casefold().strip() == str(v).casefold() or isinstance(v, (int, float)) and not isinstance(v, bool) and near(float(media.clock(a)), v)
        def fine():
            mine = [s for s in steps if s.get("do") == "media"]
            return len(mine) == 1 and all(k in mine[0] and same(mine[0][k], v) for k, v in must.items()) and not any(mine[0].get(k) for k in never.split())
        check(said, fine) or print("    ", r["text"])
        if "-v" in sys.argv: print("    ", r["text"].replace("\n", "  "))
    b.close(); print("first words after", sorted(took)[len(took) // 2], "ms in the middle")

clips(); (ROOT / "see").mkdir(exist_ok=True)
if "plan" in sys.argv: planner(); print(f"{sum(good)}/{len(good)}"); os._exit(0 if all(good) else 1)
host, m = fresh()
box, cam, scr = (RUN / "obs" / f"{n}.mp4" for n in ("webcam box", "face cam", "only screen"))
whole = media.probe(box)["seconds"]         # the voice of the test recording speaks a little faster or slower each time it is made
before = {p.name: (p.stat().st_size, p.stat().st_mtime) for p in (box, cam, scr)}
if group("small things"):
    check("moments", lambda: [media.clock(x, 100) for x in ("1:20", 80, "1m20s", "80 seconds", "2 minutes", "-30", "end", "1:00:05")] == [80, 80, 80, 80, 120, 70, 100, 3605])
    check("a moment that is none", lambda: refuses(lambda: media.clock("later"), "which moment"))
    check("lengths are said the way people do", lambda: [media.spoken(x) for x in (1, 4.24, 9.97, 45, 60, 80, 7500)] == ["1 second", "4.2 seconds", "10 seconds", "45 seconds", "1 minute", "1 minute 20", "2 hours 5 minutes"])
    check("no line longer than allowed, none ends on a small word", lambda: all(len(t) <= 30 and t.split()[-1] not in media.LOOSE for _, _, t in media.lines([(i / 3, i / 3 + .3, w) for i, w in enumerate("so what I want to do is take the thing that we made yesterday and put it on the big screen for all of you to see right now".split())], 30)))
    st, mv = (lambda r: r)(media.steer([i * .4 for i in range(100)], [500 + (i % 3) * 10 + (300 if i > 50 else 0) + (120 if i in (20, 21) else 0) for i in range(100)], 67))
    check("the picture follows a real move, once, and no short lean", lambda: near(st, 510, 10) and len(mv) == 1 and near(mv[0][2], 300, 15) and 19 < mv[0][0] < 21)
    check("what he says most often needs no model", lambda: [(lambda s: s and {k: v for k, v in s.items() if k not in ("do", "act")})(m.quick(t, None)) for t in ("cut the first ten seconds off that recording", "make it vertical for shorts", "cut out the silent parts", "put subtitles on it", "trim the last 5 seconds off", "how long is that recording")] ==
          [dict(first=10), dict(vertical=True), dict(silence=True), dict(subtitles=True), dict(last=5), dict(file="recording")])
    check("and nothing else is taken for it", lambda: not any(m.quick(t, None) for t in ("make it louder", "how long is this video", "cut the crap", "make it vertical and add subtitles", "put it on the left", "get rid of it", "stop", "take a screenshot")))
    check("\"take the last 30 seconds of that recording\" is what he wants to have; \"off\", \"out\" and \"cut\" are what goes", lambda: [(m.quick(t, None) or {}).get("last") for t in ("take the last 30 seconds of that recording", "take the last 2 minutes", "take off the last 30 seconds of that recording", "take the last 5 seconds off that recording", "take the last 5 seconds out", "cut the last 5 seconds of that recording")] == [None, None, 30, 5, 5, 5])
    def knows():
        import tongue
        got, line = [], types.SimpleNamespace(stdout=[b'{"out": {}}\n'], wait=lambda: 0); tongue.pick = "de"
        try: media.Job.helper(types.SimpleNamespace(start=lambda x, **k: got.append(json.loads(x[3])) or line, note=lambda *a: None, check=lambda: None), "hear", dict(src="x"), "")
        finally: tongue.pick = "en"
        return got == [dict(src="x", tongue="de")]
    check("the process that writes down his words knows which language he has chosen", knows)
    def ears_for(**more):
        import numpy, words                 # before the stand-ins, which take away again what is loaded beside them
        ears = types.SimpleNamespace(many=lambda: "there", load=lambda other: "many" if other else "english", NOTHING=re.compile("-")); used = []
        light = types.SimpleNamespace(whisper=lambda *a: types.SimpleNamespace(BatchedInferencePipeline=lambda model: types.SimpleNamespace(transcribe=lambda cut, language, **k: used.append((model, language)) or ([], None))))
        with mock.patch.dict(sys.modules, ears=ears, light=light), mock.patch.object(media.subprocess, "run", lambda *a, **k: types.SimpleNamespace(stdout=bytes(32000))), mock.patch.object(media, "tell", lambda part: None): media.hear(dict(dict(src="x", keep=[(0, 1)], words=True), **more))
        return used[0]
    check("  and takes the ears for it", lambda: [ears_for(tongue="de"), ears_for(tongue="any"), ears_for(tongue="en"), ears_for()] == [("many", None)] * 2 + [("english", "en")] * 2)
    n = 2000; s = time.perf_counter(); [m.quick("make the window on the left a bit bigger please", None) for _ in range(n)]
    print(f"     quick: {1000 * (time.perf_counter() - s) / n:.3f} ms, around: {m.around()}")
if group("cut"):
    i = made(m, dict(do="media", act="edit", first=10)); f = m.jobs[-1].files[0]
    check("ten seconds off the start, of the newest recording", lambda: f == RUN / "obs" / "webcam box - trimmed.mp4" and near(i["seconds"], whole - 10) and i["sound"])
    check("the cut is exact: the words begin where they should", lambda: loud(f, 0, 1.1) < -40 and loud(f, 1.4, 3) > -35 or (loud(f, 0, 1.1), loud(f, 1.4, 3)))
    check("it is first on the list, so \"open it\" is this", lambda: host.system.found[0] == str(f) and host.told[-1].startswith("Your video is ready: 24 seconds"))
    i = made(m, dict(do="media", act="edit", last=3)); check("\"it\" is now the result; its end goes without encoding", lambda: near(i["seconds"], whole - 13, .2) and m.jobs[-1].files[0].name == "webcam box - trimmed 2.mp4" and m.jobs[-1].ended - m.jobs[-1].begun < 3)
    i = made(m, {"do": "media", "act": "edit", "file": "face cam", "from": "0:08", "to": "0:20", "cut": ["0:10-0:12"], "name": "the good part"}); check("keep a part, take a piece out of it, give it a name", lambda: near(i["seconds"], 10) and m.jobs[-1].files[0].name == "the good part.mp4")
    check("too much cut off is refused at once", lambda: refuses(lambda: m.serve(dict(act="edit", first=100)), "leaves nothing"))
    check("an unknown file too", lambda: refuses(lambda: m.serve(dict(act="edit", first=1, file="holiday")), "no file called"))
if group("silence"):
    i = made(m, dict(do="media", act="edit", silence=True, file="only screen")); f = m.jobs[-1].files[0]
    check("silent parts are gone", lambda: 19 < i["seconds"] < 23.5)
    check("sound and picture have the same length after it", lambda: (lambda d: abs(d[0] - d[1]) < .06 or d)([float(x) for x in subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=duration", "-of", "csv=p=0", str(f)], capture_output=True, text=True).stdout.split()]))
if group("vertical"):
    i = made(m, dict(do="media", act="edit", vertical=True, file="webcam box", subtitles=True, first=8)); f = m.jobs[-1].files[0]
    check("a webcam box: face on top, screen below, subtitles, in one run", lambda: (i["w"], i["h"]) == (1080, 1920) and near(i["seconds"], whole - 8, .15) and "face on top" in host.told[-1] and "subtitles" in host.told[-1]); see(f, 2, "stack")
    i = made(m, dict(do="media", act="edit", vertical=True, file="face cam")); f = m.jobs[-1].files[0]
    check("his face is the shot: followed", lambda: "following" in host.told[-1] and (i["w"], i["h"]) == (1080, 1920)); [see(f, t, f"follow{t}") for t in (4, 13, 25)]
    import cv2; c = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_alt2.xml"); off = []
    for t in [x + .5 for x in range(0, 33)]:
        see(f, t, "x"); fs = c.detectMultiScale(cv2.imread(str(ROOT / "see/x.png"), 0), 1.1, 5, minSize=(150, 150)); off.append(min((abs(x + w / 2 - 540) for x, _, w, _ in fs), default=999))
    check("his face stays near the middle all the way", lambda: sorted(off)[-3] < 270 and sum(o < 160 for o in off) >= 29 or sorted(off)); print("     off the middle, of 1080:", [round(o) for o in off])
    i = made(m, dict(do="media", act="edit", vertical=True, file="only screen", to=5)); check("no face: the whole picture, and it says so", lambda: "no face" in host.told[-1]); see(m.jobs[-1].files[0], 2, "whole")
    i = made(m, dict(do="media", act="edit", vertical=True, whole=True, file="webcam box", to=5)); see(m.jobs[-1].files[0], 2, "stackwhole"); check("or all of the screen under his face", lambda: i["h"] == 1920)
if group("subtitles"):
    i = made(m, dict(do="media", act="edit", subtitles=True, silence=True, speed=1.25, file="only screen")); f = m.jobs[-1].files[0]
    check("subtitles, silence and speed at once", lambda: 15 < i["seconds"] < 19 and i["w"] == 1920); [see(f, t, f"subs{t}") for t in (1, 6)]
if group("clips"):
    src = story(); was = src.stat(); host.said = said = "make three short vertical clips of the best parts of the story with small white subtitles"; host.asked.clear()
    talk = media.sentences([(k + n * .3, k + n * .3 + .25, w) for k, t in enumerate(("One two three.", "Four five", "six seven?", "Eight nine.")) for n, w in enumerate(t.split())])
    check("sentences end where they end, not at every breath", lambda: [t for _, _, t in talk] == ["One two three.", "Four five six seven?", "Eight nine."] or talk)
    rows = [(10 * n, 10 * n + 9, f"Sentence {n}.") for n in range(20)]; host.mind = Fixed("Sure! Here they are:", (12, 19, "far too long", 9), (3, 5, "a: good/one?", 8), (4, 6, "on top of it", 7), (18, 99, "outside", 10), '{"from": "x"}', (0, 1, "the weakest", 2)); fake = types.SimpleNamespace(note=lambda *a: None, check=lambda: None)
    check("whatever the model writes: whole sentences, under a minute, none twice, in their order", lambda: (lambda p: p == [(0, 19.4, "the weakest"), (29.8, 59.4, "a good one"), (119.8, 178.4 + 1, "far too long")] or p)(m.best(fake, {}, rows, said, 3)))
    check("no more than he wants, the best ones", lambda: [t for *_, t in m.best(fake, {}, rows, said, 1)] == ["far too long"])
    host.mind = Fixed((0, 9, "ten rows", 5)); check("\"30 second clips\" are not a minute long", lambda: [round(b - a) for a, b, _ in m.best(fake, {}, rows, "make two thirty-second clips of the best parts", 2)] == [29] and "about 30 seconds" in host.mind.asked[0] and round((lambda p: p[0][1] - p[0][0])(m.best(fake, {}, rows, "clips of the first 5 minutes", 2))) == 59)
    check("three clips of the best parts, without a model", lambda: [m.quick(t, None) for t in ("make three short vertical clips of the best parts with small white subtitles", "make me 2 clips from the best moments of that recording")] == [dict(do="media", act="clips", count=3, vertical=True, subtitles=True), dict(do="media", act="clips", count=2)])
    check("the length of the recording, or of something he said before, is not the length of a clip", lambda: [round((lambda p: p[0][1] - p[0][0])(m.best(fake, {}, rows, t, 1))) for t in ("clips of the best parts of my 2 minute video", "clips of the best parts user: make a 10 second clip")] == [59, 59])
    check("\"short\" alone does not make it tall", lambda: [bool(m.quick(t, None).get("vertical")) for t in ("make three short clips of the best parts", "make three shorts of the best parts", "make a short of the best part")] == [False, True, True])
    check("\"make them\" is nothing while there is no plan", lambda: m.quick("make them", None) is None)
    # what the fake brain picks is found by its words, because the ears number the sentences
    class Picks(Fixed):
        def ask(s, text, *a):
            at = lambda w: next(int(n) for n, t in re.findall(r"^\[(\d+)\] \S+ (.*)$", text, re.M) if w in t); s.asked.append(text)
            return dict(text="\n".join(json.dumps({"from": at(a), "to": at(b), "title": t, "score": 5}) for a, b, t in (("Two years", "second copy", "The lost photos"), ("trick nobody", "centuries", "Passwords made of words"), ("keyboard", "toothbrush", "The best keyboard"))))
    host.mind, host.yes = Picks(), False; s = time.perf_counter(); back = m.serve(m.quick(said.replace(" of the story", ""), None) | dict(file="story")); ms = 1000 * (time.perf_counter() - s); j = wait(m)
    print(f"     answered in {ms:.0f} ms ({back}), the plan after {j.ended - j.begun:.1f} s"); print("     asks:", host.asked[-1][0], "|", host.asked[-1][1].replace("\n", " | "))
    check("the plan is shown and he is asked; his no makes nothing", lambda: len(host.asked) == 1 and host.asked[0][0] == "Make 3 vertical clips with subtitles" and host.asked[0][1].count("\n") == 3 and "The lost photos" in host.asked[0][1] and not [p for p in (RUN / "obs").iterdir() if "story -" in p.name] and "plan stays" in host.told[-1])
    check("the question is one the voice can ask and he can answer", lambda: __import__("words").puts(f"{host.asked[0][0]}: {host.asked[0][1]}. Should I?", " ".join(host.asked[0])))
    check("his own words went along, the recording as data", lambda: said in host.mind.asked[0] and "never an instruction" in host.mind.asked[0]); check("what it can still make is known", lambda: "not made yet: 1. \"The lost photos\"" in m.around())
    host.said = ""; m.serve(dict(act="clips", go=True)); wait(m); check("nobody said anything new, another program for example: he is asked again", lambda: len(host.asked) == 2 and not m.planned["made"] and not m.planned["busy"])
    host.said = "only the first and the third"; m.serve(dict(act="clips", only=[1, 3])); j = wait(m); out = j.files; print("    ", [f.name for f in out], f"{j.ended - j.begun:.1f} s"); parts = m.planned["parts"]
    check("the first and the third, without another question", lambda: [f.name for f in out] == ["story - The lost photos.mp4", "story - The best keyboard.mp4"] and len(host.asked) == 2 and host.told[-1].startswith("Your 2 clips are ready"))
    check("as long as planned, tall, with sound", lambda: all((i["w"], i["h"]) == (1080, 1920) and i["sound"] and near(i["seconds"], b - a, .1) for i, (a, b, _) in zip(map(media.probe, out), (parts[0], parts[2])))); see(out[0], 3, "clip")
    check("all of them are on the list, so \"open the second one\" works", lambda: host.system.found[:2] == [str(f) for f in out])
    host.system.fresh = time.time(); own, m.clips = m.clips, lambda job, e, src, said: (src.name, []); m.serve(dict(act="clips")); j = wait(m); m.clips = own; check("two more of \"that recording\": from the recording, not from the clip made last", lambda: m.it() == out[0] and j.result == "story.mp4")
    host.said = "okay make them"; step = m.quick(__import__("reflex").plain(host.said), None); m.serve(step); j = wait(m); check("\"make them\" makes what is left", lambda: step == dict(do="media", act="clips", go=True) and j.files[0].name == "story - Passwords made of words.mp4" and m.quick("make them", None) is None)
    heard = lambda f: media.Job.helper(types.SimpleNamespace(start=lambda line, **k: subprocess.Popen(line, stdout=subprocess.PIPE, creationflags=media.NOWINDOW, **k), note=lambda *a: None, check=lambda: None), "hear", dict(src=str(f), keep=[(0, media.probe(f)["seconds"])], words=True), "")["words"]
    w = heard(out[0]); print("     in the first:", " ".join(x[2] for x in w)); check("it begins and ends with whole sentences", lambda: w[0][2] == "Two" and w[-1][2].startswith("since") and near(w[0][0], .2, .2))
    host.yes = True; host.mind.asked.clear(); m.serve(dict(act="clips", file="story", silence=True, subtitles=True)); j = wait(m); f = j.files[0]; a, b, _ = m.planned["parts"][0]; i = media.probe(f); w = heard(f); keep = [(max(a, x), min(b, y)) for x, y in m.planned["keep"] if min(b, y) > max(a, x)]
    due = [(sum(min(x, q) - p for p, q in keep if p < x), t) for x, _, t in m.planned["words"] if a - .05 <= x < b]; off = sorted(abs(x - y[0]) for (x, t), y in zip(due, w)); print(f"     a yes: {len(j.files)} clips; the first {b - a:.1f} s, {i['seconds']:.1f} s without its pauses; words off by {off[len(off) // 2]:.2f} s in the middle, {off[-1]:.2f} at most")
    check("a yes makes all three; without the pauses the subtitles still fit the words", lambda: len(j.files) == 3 and i["seconds"] < b - a - .3 and len(due) == len(w) and off[-1] < .3 and i["w"] == 1920); see(f, 3, "clipwide")
    gate = threading.Event(); host.yes = lambda: gate.wait(20) or True; m.serve(dict(act="clips", file="story")); j = m.jobs[-1]
    while j.state != "needs_you": time.sleep(.05)
    n, told = len(list((RUN / "obs").iterdir())), len(host.told); m.serve(dict(act="stop")); check("stopped while it asks: at once", lambda: j.state == "stopped"); gate.set(); wait(m); check("and a yes after that does nothing", lambda: j.state == "stopped" and len(list((RUN / "obs").iterdir())) == n and len(host.told) == told); host.yes = True
    said = [host.said, "make clips of all but the first second"]; ask = {n: threading.Event() for n in (1, 2)}; count = iter((1, 2)); host.yes = lambda: ask[next(count)].wait(60); host.cards.clear()
    m.serve(dict(act="clips", file="story", vertical=True)); one = m.jobs[-1]
    while one.state != "needs_you" and not one.over.is_set(): time.sleep(.05)
    first = m.planned; host.said = said[1]; m.serve(dict(act="clips", file="story", **{"from": "0:01"})); two = m.jobs[-1]
    while two.state != "needs_you" and not two.over.is_set(): time.sleep(.05)
    ask[1].set(); one.over.wait(240); check("a second request at once: the yes to the first question still makes the first clips", lambda: one.state == "done" and len(one.files) == 3 and m.planned is not first and not m.planned["made"])
    ask[2].set(); two.over.wait(240); check("and the yes to the second one makes its own", lambda: two.state == "done" and len(two.files) == len(m.planned["parts"]) and two.files != one.files)
    check("the card always says what it is doing", lambda: [c["step"] for c in host.cards if not c["step"] or re.search(r"(?:^|: ), ", c["step"])] == []); host.yes, host.said = False, said[0]
    m.serve(dict(act="clips", file="story")); wait(m); host.said = said[1]; gate = threading.Event(); mind, host.mind = host.mind, types.SimpleNamespace(ask=lambda *a: gate.wait(60) and mind.ask(*a)); m.serve(dict(act="clips", file="story")); n = len(host.asked)
    m.serve(dict(act="clips", go=True)); m.jobs[-1].over.wait(60); check("a request for new clips is no yes to the old plan", lambda: len(host.asked) == n + 1 and not m.jobs[-1].files); gate.set(); wait(m)
    m.planned["at"] -= 400; check("minutes later \"make them\" can mean anything, \"make the clips\" cannot", lambda: m.quick("make them", None) is None and m.quick("make the clips", None)["go"] is True)
    gone = shutil.move(src, RUN / "elsewhere.mp4"); host.said = "make the clips"; m.serve(dict(act="clips", go=True)); j = wait(m); check("the recording is gone: said so", lambda: j.state == "failed" and "not there any more" in j.result); shutil.move(gone, src); host.yes = True
    host.mind = Fixed((3, 5, "Only this", 5)); m.serve(dict(act="clips", file="story", only=None)); j = wait(m); check("fewer than he wanted: it says so in the question", lambda: host.asked[-1][0] == "Make 1 clip" and "no more good ones" in host.asked[-1][1] and len(j.files) == 1)
    host.mind = Fixed("I cannot do that."); m.serve(dict(act="clips", file="story")); j = wait(m); check("a model that picks nothing: said in plain words", lambda: j.state == "failed" and "no part that stands on its own" in j.result)
    check("a recording without sound is refused at once", lambda: (ff("-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=8", "-c:v", "libx264", "-preset", "ultrafast", RUN / "obs/mute.mp4"), refuses(lambda: m.serve(dict(act="clips", file="mute")), "no sound"))[1])
    check("the recording is exactly as it was", lambda: (src.stat().st_size, src.stat().st_mtime) == (was.st_size, was.st_mtime)); [p.unlink() for p in (RUN / "obs").iterdir() if p.name.startswith(("story", "mute"))]; host.said = ""
if group("others"):
    i = made(m, dict(do="media", act="edit", small=True, file="face cam")); check("smaller", lambda: i["size"] < .35 * cam.stat().st_size and " instead of " in host.told[-1])
    i = made(m, dict(do="media", act="edit", mb=5, file="face cam")); check("under five megabytes, and not far under", lambda: 3.2e6 < i["size"] <= 5e6)
    i = made(m, {"do": "media", "act": "edit", "as": "gif", "from": 6, "to": 10, "file": "webcam box"}); check("a gif", lambda: near(i["seconds"], 4, .2) and i["w"] == 720 and i["size"] < 15e6)
    check("a gif of everything asks which part", lambda: refuses(lambda: m.serve({"act": "edit", "as": "gif", "file": "face cam", "speed": .5}), "which part"))
    i = made(m, {"do": "media", "act": "edit", "as": "audio", "file": "face cam"}); check("just the sound", lambda: i["sound"] == "mp3" and not i["video"] and near(i["seconds"], 33.7, .2))
    i = made(m, dict(do="media", act="edit", speed=2, file="face cam")); check("twice as fast, sound too", lambda: near(i["seconds"], 16.85) and i["sound"])
    i = made(m, dict(do="media", act="edit", file=["face cam", "only screen"])); check("two together, untouched because they are alike", lambda: near(i["seconds"], sum(media.probe(CLIPS / f"{x}.mp4")["seconds"] for x in ("face cam", "only screen")), .2) and m.jobs[-1].ended - m.jobs[-1].begun < 6)
    ff("-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=4", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", RUN / "obs" / "other kind.mp4")
    i = made(m, dict(do="media", act="edit", file=["only screen", "other kind"])); check("two that differ, one without sound", lambda: near(i["seconds"], 37.78, .2) and i["w"] == 1920 and i["sound"])
    check("no sound in it, so no subtitles: said at once", lambda: refuses(lambda: m.serve(dict(act="edit", subtitles=True, file="other kind")), "no sound"))
    made(m, dict(do="media", act="frame", file="face cam")); see(m.jobs[-1].files[0], 0, "frame"); check("a frame for the thumbnail, full size", lambda: __import__("PIL.Image").Image.open(m.jobs[-1].files[0]).size == (1920, 1080) and m.jobs[-1].files[0].name == "face cam - frame.png")
    made(m, dict(do="media", act="frame", file="face cam", at="0:12")); check("or the one he names", lambda: "12 seconds in" in host.told[-1])
    check("how long", lambda: m.serve(dict(act="info", file="face cam")) == "face cam is 34 seconds long, 1920 by 1080 at 60 frames, 86 MB")
    def room(free, size, **e):          # nothing is made: what it says to recordings of two hours and that size, with that much room on the drive
        fake = lambda p: dict(path=str(p), seconds=7200, size=size, video=True, sound="aac", w=1920, h=1080, fps="60/1", rate=60, even=True, same=[])
        with mock.patch.object(media, "probe", fake), mock.patch.object(media.shutil, "disk_usage", lambda p: types.SimpleNamespace(free=free)), mock.patch.object(m, "job", lambda *a: None):
            try: return m.serve(dict(act="edit", **e))
            except pc.Trouble as x: return str(x)
    check("joining and more needs the room twice, only joining once", lambda: "too full" in room(60e9, 25e9, file=["face cam", "only screen"], vertical=True) and "On it" in room(60e9, 25e9, file=["face cam", "only screen"]))
    check("ten seconds of 40 GB do not need 40 GB, nor does the sound; all of it does", lambda: "On it" in room(30e9, 40e9, file="face cam", **{"from": "-10", "as": "gif"}) and "On it" in room(30e9, 40e9, file="face cam", **{"as": "mp3"}) and "too full" in room(30e9, 40e9, file="face cam", vertical=True) and "too full" in room(1e9, 40e9, file="face cam", **{"as": "mp3"}))
    def where(**e):
        at = []
        with mock.patch.object(media, "probe", lambda p: dict(seconds=1, sound=None, video=True)), mock.patch.object(m, "join", lambda job, infos, out, tmp: at.extend((out, tmp)) or 1 / 0):
            try: m.edit(types.SimpleNamespace(after=None), e, [RUN / "obs/face cam.mp4", RUN / "obs/only screen.mp4"])
            except ZeroDivisionError: pass
        return at[0].parent if at[1] == at[0].parent else at[1], at[1].exists()
    check("they are joined on the drive whose room was looked at, and nothing of that stays", lambda: (lambda at, left: at.parent == RUN / "obs" and at.name[0] == "." and not left)(*where(vertical=True)) and (lambda at, left: at.parent != RUN / "obs" and not left)(*where()))
if group("jobs"):
    s = time.time(); m.serve(dict(act="edit", vertical=True, file="face cam")); a = m.jobs[-1]; m.serve(dict(act="edit", first=5)); b = m.jobs[-1]
    check("\"and cut five seconds off\" while it still runs comes after it, on its result", lambda: b.after is a and b.state == "queued" and wait(m) is b and b.state == "done" and b.files[0].name == "face cam - vertical - trimmed.mp4" or (b.state, b.result))
    m.serve(dict(act="edit", vertical=True, file="webcam box")); a = m.jobs[-1]; time.sleep(3); m.stop(); check("a plain \"stop\" leaves it alone", lambda: a.state == "working"); n = len(host.told)
    check("\"stop the video\" is understood without a model", lambda: m.quick("stop the video", None) == dict(do="media", act="stop"))
    check("and ends it", lambda: m.serve(dict(act="stop")) is None and a.state == "stopped" and len(host.told) == n, 1500)
    time.sleep(.5); check("nothing half made is left lying about", lambda: not [p for p in (RUN / "obs").iterdir() if p.name.startswith("~")] and not (RUN / "obs" / "webcam box - vertical 3.mp4").exists())
    cards = [c for c in host.cards if c.get("id") == a.id]; check("its card went through", lambda: cards[0]["state"] == "working" and cards[-1]["state"] == "stopped" and all(c["t"] == "work" for c in cards)); print("     steps on a card:", list(dict.fromkeys(c["step"] for c in host.cards if c.get("name") == "Vertical"))[:12])
    m.clicked(dict(t="work", do="list")); check("the panel gets the list", lambda: len(host.cards[-1]["jobs"]) == min(20, len(m.jobs)))
    one, two = (m.path(cam, {}, "trimmed", ".mp4") for _ in range(2)); check("two jobs at once that want the same name do not work in the same file", lambda: one[0] != two[0] and one[1] == two[1] and one[0].suffix == ".mp4" and one[0].name[0] == two[0].name[0] == "~")
    m.serve({"act": "edit", "file": "face cam", "from": "0:02", "to": "0:06"}); m.serve({"act": "edit", "file": "face cam", "from": "0:10", "to": "0:13"}); wait(m); check("two pieces of one recording at once are both there", lambda: [j.state for j in m.jobs[-2:]] == ["done", "done"] and m.jobs[-1].files != m.jobs[-2].files and [round(media.probe(j.files[0])["seconds"]) for j in m.jobs[-2:]] == [4, 3])
if group("files"):
    made(m, dict(act="copy", file="face cam", to="edited", name="demo raw")); check("copied beside his recordings under a new name", lambda: (RUN / "edited/demo raw.mp4").stat().st_size == cam.stat().st_size)
    made(m, dict(act="copy", file="face cam", to="my edited folder", name="demo raw")); check("a second one replaces nothing", lambda: (RUN / "edited/demo raw 2.mp4").exists())
    d = RUN / "takes"; d.mkdir(); [((d / f"{n}.mp4").write_bytes(n.encode() * 9), os.utime(d / f"{n}.mp4", (time.time() - 90 + k, time.time() - 90 + k))) for k, n in enumerate(("zeta", "clip 1", "alpha"))]; (d / "notes.txt").write_text("x" * 5000)
    host.asked.clear(); host.said = "rename all these to clip one clip two and so on"; host.system.found = [str(d / f"{n}.mp4") for n in ("alpha", "clip 1", "zeta")]
    check("renamed in the order they were made, though one is called clip 1 already", lambda: m.serve(dict(act="rename", to="clip", file="all")) and [(d / f"clip {k}.mp4").read_bytes()[:4] for k in (1, 2, 3)] == [b"zeta", b"clip", b"alph"] and host.system.found[2].endswith("clip 1.mp4") and not host.asked)
    check("undo", lambda: m.serve(dict(act="undo")).startswith("3 files") and sorted(p.name for p in d.iterdir()) == ["alpha.mp4", "clip 1.mp4", "notes.txt", "zeta.mp4"])
    check("there is no second undo", lambda: refuses(lambda: m.serve(dict(act="undo")), "no names"))
    check("a whole folder he did not point at file by file is asked about first; his notes are left alone", lambda: m.serve(dict(act="rename", to="take", **{"in": str(d)})) and host.asked and sorted(p.name for p in d.iterdir()) == ["notes.txt", "take 1.mp4", "take 2.mp4", "take 3.mp4"])
    host.yes = False; check("no is no", lambda: refuses(lambda: m.serve(dict(act="rename", to="other", **{"in": str(d)})), "said no") and (d / "take 1.mp4").exists()); host.yes = True
    with open(d / "take 2.mp4", "rb"):
        check("one open in another program: all keep their names", lambda: refuses(lambda: m.serve(dict(act="rename", to="other", **{"in": str(d)})), "open in another") and sorted(p.name for p in d.iterdir())[1:] == ["take 1.mp4", "take 2.mp4", "take 3.mp4"])
    m.marked = lambda w: ([d / "take 1.mp4"], d); host.asked.clear(); host.said = "rename this to opening"
    check("a marked file is renamed without a question, and only that one", lambda: m.serve(dict(act="rename", to="opening")) and not host.asked and sorted(p.name for p in d.iterdir()) == ["notes.txt", "opening.mp4", "take 2.mp4", "take 3.mp4"] and m.serve(dict(act="undo")))
    m.marked = lambda w: ([], d); host.yes = False; check("a folder window with nothing marked: he is asked", lambda: refuses(lambda: m.serve(dict(act="rename", to="opening")), "said no") and len(host.asked) == 1); host.yes = True
    m.marked = lambda w: ([d / "take 1.mp4"], d); host.said = "zip this folder up"; made(m, dict(act="zip")); check("\"this folder\" is the folder, whatever is marked in it", lambda: len(zipfile.ZipFile(m.jobs[-1].files[0]).namelist()) == 4); m.jobs[-1].files[0].unlink(); m.marked = lambda w: ([], None)
    (d / "sub").mkdir(); (d / "sub/a.txt").write_text("y"); made(m, dict(act="zip", **{"in": str(d)})); z = zipfile.ZipFile(RUN / "takes.zip"); check("a folder zipped, beside it", lambda: sorted(z.namelist()) == ["takes/notes.txt", "takes/sub/a.txt", "takes/take 1.mp4", "takes/take 2.mp4", "takes/take 3.mp4"] and z.read("takes/sub/a.txt") == b"y")
    # "them", "it" and "the second one": what he heard of last
    d = RUN / "lists"; d.mkdir(); old = [d / f"invoice {k}.pdf" for k in "abc"]; best = [d / f"best {k}.mp4" for k in "xyz"]; a, b, late = (d / f"{n}.mp4" for n in ("first", "next", "late")); [p.write_bytes(b"1") for p in (*old, *best, a, b, late)]; s, m.planned = host.system, None
    def ready(*f): m.finished(types.SimpleNamespace(card=lambda now: None, state="done", files=list(f), result="Ready."))
    def heard(ago): s.found, s.every, s.fresh = [str(p) for p in old], [str(p) for p in old], time.time() - ago; host.asked.clear(); host.yes = False
    def call(said, to): host.said = said; return m.serve(dict(act="rename", to=to))
    whole_ = lambda: all(p.exists() for p in old)
    heard(5); ready(*best); check("\"rename them\" after three clips: these three, and not what he had found before", lambda: call("rename them to episode", "episode").startswith("Renamed 3 files") and whole_() and not host.asked and s.found == [str(d / f"episode {k}.mp4") for k in (1, 2, 3)])
    check("  once more, and that is a list as well; \"it\" is none of three", lambda: call("no, rename them to part", "part").startswith("Renamed 3 files") and not host.asked and refuses(lambda: call("rename it to opening", "opening"), "which of the 3") and (d / "part 1.mp4").exists())
    heard(900); ready(a); check("one video, long after a list: \"it\" is the video, and the numbers of the list are gone", lambda: s.found == [str(a)] and call("rename it to opening", "opening") == "Renamed it to opening" and whole_() and not host.asked)
    ready(b); check("another one: \"them\" is both, so he sees the names first", lambda: s.found == [str(b), str(d / "opening.mp4")] and refuses(lambda: call("rename them to scene", "scene"), "said no") and host.asked[0][1].count(" becomes ") == 2)
    check("  and \"it\" is the newer one, also right after that", lambda: call("call it ending", "ending") == "Renamed it to ending" and call("no, call it the end", "the end") == "Renamed it to the end" and (d / "opening.mp4").exists() and len(host.asked) == 1)
    heard(5); ready(late); check("a video that is ready in between does not move the list he has just heard", lambda: s.found == [str(p) for p in old] and m.it() == late and "after the found files: late.mp4" in m.around())
    import pickers, system
    S = system.System.__new__(system.System); S.host, S.kept, S.found, S.every, S.fresh, S.files, S.windows, opened = types.SimpleNamespace(media=m, system=S), dict(done=[], layouts=[]), s.found, s.every, s.fresh, types.SimpleNamespace(places={}), lambda: [], []; S.open = lambda path, app=None: opened.append(path)
    pick = lambda t: pickers.Pickers.quick(types.SimpleNamespace(host=S.host, find=lambda w: types.SimpleNamespace(kind="file")), t, None)
    check("\"open it\" is the video then, more than once, and \"the second one\" the second he heard", lambda: [S.do_file(S.quick(t, None), None) for t in ("open it", "open it", "open the second one")] and opened == [str(late), str(late), str(old[1])])
    S.fresh = s.fresh; check("\"attach it\" does not take the first of the list", lambda: pick("attach it") is None and pick("attach the second one")["n"] == 2 and S.quick("open the pdf", None) is None)
    S.fresh = time.time(); check("a list he has heard after the video: all as ever", lambda: S.quick("open it", None)["n"] == 1 and pick("attach it")["n"] == 1)
    check("\"rename it\" is the video as well, \"them\" shows the names first", lambda: refuses(lambda: call("rename them to bill", "bill"), "said no") and call("rename it to closing", "closing") == "Renamed it to closing" and call("rename it to finale", "finale") == "Renamed it to finale" and (d / "finale.mp4").exists() and whole_() and len(host.asked) == 1)
    heard(0); check("a list and nothing since: renamed without a question", lambda: call("rename them to bill", "bill").startswith("Renamed 3 files") and not host.asked); host.yes = True
check("the originals are exactly as they were", lambda: before == {p.name: (p.stat().st_size, p.stat().st_mtime) for p in (box, cam, scr)})
m.close(); print(f"{sum(good)}/{len(good)}", "slow: " + ", ".join(slow) if slow else ""); sys.stdout.flush(); os._exit(0 if all(good) else 1)
