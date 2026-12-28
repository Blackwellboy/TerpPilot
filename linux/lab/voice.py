"""Tries the voice for real, without a microphone or a loudspeaker: a sound server of its own, a virtual room, and another voice that talks into it.

    python lab/voice.py                 everything
    python lab/voice.py hear            words heard, and how long after the end of a sentence they are there
    python lab/voice.py talk            the voice: how soon it begins, how soon it is silent
    python lab/voice.py call            both at once: talking over it, and whether it hears itself
    python lab/voice.py trouble         muted, silent, unplugged

--pipewire: with PipeWire instead of PulseAudio. --plain: with its own programs only. TERPPILOT_MODELS: where the models are.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np

SAY = """Open Firefox and go to github dot com.|Play the next song.|What is the weather like in Berlin tomorrow?|Set a timer for ten minutes.|Close this window please.|Send a message to Priya that I will be fifteen minutes late.
Turn the volume down to thirty percent.|Search for a cheap flight from London to New York next Friday.|Stop.|Scroll down a bit and click the second link.|Write a short reply that says thank you, I will look at it on Monday.
Take a screenshot and save it in my pictures folder.|No, the other one.|Undo that.|Remind me to call the dentist at half past nine.|Yes.""".replace("\n", "|").split("|")
SAME = {w: str(n) for n, w in enumerate("zero one two three four five six seven eight nine ten".split())} | {"fifteen": "15", "thirty": "30"}


def words(text):
    text = text.lower().replace("%", " percent").replace("9:30", "half past nine").replace(".com", " dot com").replace("git hub", "github")
    return [SAME.get(w, w) for w in re.findall(r"[a-z0-9']+", text)]


def wrong(a, b):
    a, b = words(a), words(b)
    row = list(range(len(b) + 1))
    for i, x in enumerate(a):
        new = [i + 1]
        for j, y in enumerate(b):
            new.append(min(new[-1] + 1, row[j + 1] + 1, row[j] + (x != y)))
        row = new
    return row[-1]


class Room:
    """A sound server of its own. What is played into "mouth" comes out of the microphone "test_mic"; "speakers" is the loudspeaker."""

    def __init__(self, pipewire=False):
        self.dir = tempfile.mkdtemp(prefix="terp-voice-")
        os.chmod(self.dir, 0o700)
        for k in ("PULSE_SERVER", "PULSE_SINK", "PULSE_SOURCE", "PIPEWIRE_REMOTE", "WAYLAND_DISPLAY"):
            os.environ.pop(k, None)
        os.environ.update(XDG_RUNTIME_DIR=self.dir, PULSE_RUNTIME_PATH=self.dir + "/pulse", HOME=self.dir, XDG_CONFIG_HOME=self.dir + "/config", XDG_STATE_HOME=self.dir + "/state")
        self.jobs = []
        run = lambda *c: self.jobs.append(subprocess.Popen(c, stdout=subprocess.DEVNULL, stderr=open(self.dir + "/log", "ab"), start_new_session=True))
        if pipewire:
            out = subprocess.run(["dbus-daemon", "--session", "--fork", "--print-address=1", "--print-pid=1"], capture_output=True, text=True).stdout.split()
            os.environ["DBUS_SESSION_BUS_ADDRESS"], self.bus = out[0], int(out[1])
            run("pipewire")
            time.sleep(1.5)
            conf = Path(self.dir, "config/wireplumber/bluetooth.lua.d/80-no-logind.lua")        # there is no login session here
            conf.parent.mkdir(parents=True)
            conf.write_text('bluez_monitor.enabled = false\nbluez_monitor.properties = bluez_monitor.properties or {}\nbluez_monitor.properties["with-logind"] = false\n')
            run("wireplumber")
            time.sleep(1)
            run("pipewire-pulse")
        else:
            self.bus = 0
            run("pulseaudio", "-n", "--daemonize=no", "--exit-idle-time=-1", "--disable-shm=yes", "-L", "module-native-protocol-unix")
        for _ in range(60):
            if subprocess.run(["pactl", "info"], capture_output=True).returncode == 0:
                break
            time.sleep(.1)
        self.load("module-null-sink", "sink_name=speakers", "rate=48000")
        self.load("module-null-sink", "sink_name=mouth", "rate=48000")
        self.mic = self.load("module-remap-source", "source_name=test_mic", "master=mouth.monitor", "source_properties=device.description=TestMic")
        self.do("set-default-sink", "speakers")
        self.do("set-default-source", "test_mic")
        time.sleep(.3)

    def do(self, *c):
        r = subprocess.run(["pactl", *c], capture_output=True, text=True, timeout=5)
        if r.returncode:
            print("pactl", *c, r.stderr.strip())
        return r.stdout.strip()

    def load(self, *c):
        return self.do("load-module", *c)

    def hiss(self):
        """The room is never quite silent."""
        n = (np.random.default_rng(1).normal(0, .0012, 48000 * 2) * 32767).astype("<i2").tobytes()
        p = subprocess.Popen(["pacat", "--raw", "--rate=48000", "--channels=1", "--format=s16le", "--device=mouth"], stdin=subprocess.PIPE, start_new_session=True)

        def go():
            try:
                while True:
                    p.stdin.write(n)
            except (OSError, ValueError):
                pass
        threading.Thread(target=go, daemon=True).start()
        self.jobs.append(p)
        return p

    def says(self, raw, rate):
        """Somebody says this into the microphone. Gives the moment when the last of it was in the air."""
        p = subprocess.Popen(["pacat", "--raw", f"--rate={rate}", "--channels=1", "--format=s16le", "--latency-msec=30", "--device=mouth"], stdin=subprocess.PIPE, start_new_session=True)
        x = np.frombuffer(raw, "<i2")
        at = np.nonzero(np.abs(x.astype(int)) > 400)[0]
        x = x[max(0, at[0] - rate // 7):at[-1] + rate // 50]
        start = time.monotonic()
        p.stdin.write(x.tobytes() + b"\0\0" * (rate // 10))
        p.stdin.close()
        p.wait()                                        # it waits until all of it was played
        return max(start + len(x) / rate, time.monotonic() - .13)

    def close(self):
        for p in self.jobs[::-1]:
            p.kill()
            p.wait()
        if self.bus:
            os.kill(self.bus, 15)
        shutil.rmtree(self.dir, ignore_errors=True)


class Heard:
    def __init__(self):
        self.rows, self.finals, self.states, self.notes, self.cuts, self.new = [], [], [], [], [], threading.Event()

    def heard(self, text, final):
        self.rows.append((time.monotonic(), text, final))
        if final:
            self.finals.append((time.monotonic(), text))
            self.new.set()

    def how(self):
        t0 = time.monotonic()
        return dict(heard=self.heard, state=lambda s: self.states.append((time.monotonic(), s)), note=lambda t: (self.notes.append(t), print("   note:", t)), cut=lambda a, b: self.cuts.append((time.monotonic(), a, b)))


def other_voice(name):
    from terp.voice import tongue
    return tongue.Espeak() if name == "espeak-ng" else tongue.Neural(name)


def listen(settings, who):
    from terp.voice.talk import Talk
    got = Heard()
    t = Talk(settings, **got.how())
    t.warm()
    t.ears.ready.wait(60)
    t.start()
    time.sleep(1.2)
    bad = count = 0
    late, first = [], []
    for text in SAY:
        raw, rate = who.sound(text, 1)
        got.new.clear()
        n, r = len(got.finals), len(got.rows)
        began = time.monotonic()
        ended = room.says(raw, rate)
        got.new.wait(4)
        time.sleep(.25)
        said = " ".join(x for _, x in got.finals[n:])
        e = wrong(text, said)
        bad, count = bad + e, count + len(words(text))
        if got.finals[n:]:
            late.append(got.finals[-1][0] - ended)
        if got.rows[r:]:
            first.append(got.rows[r][0] - began)
        if e or len(got.finals) - n != 1:
            print(f"   {text!r} -> {[x for _, x in got.finals[n:]]}")
    print(f"  {t.ears.model.name}, {who.name}: {bad} of {count} words wrong ({100 * bad / count:.1f}%), text after the end of speech: median {np.median(late):.2f} s, worst {max(late):.2f} s; first words {np.median(first):.2f} s after the beginning. Reading took {t.ears.took:.2f} s, load of the PC {os.getloadavg()[0]:.0f} on {os.cpu_count()} cores")
    t.close()


def hear():
    for model in settings_models:
        for who in [v for v in ("lessac", "ryan", "alba", "espeak-ng") if v == "espeak-ng" or v in here][:int(os.environ.get("VOICES", 3))]:
            listen(dict(ears_model=model, voice="off"), other_voice(who))


def recorder():
    """What comes out of the loudspeaker: [(when, how loud)] in steps of 5 ms."""
    p = subprocess.Popen(["parec", "--raw", "--rate=16000", "--channels=1", "--format=s16le", "--latency-msec=10", "--process-time-msec=5", "--device=speakers.monitor"], stdout=subprocess.PIPE, start_new_session=True, bufsize=0)
    rows = []

    def go():
        while got := p.stdout.read(160):
            x = np.frombuffer(got[:len(got) // 2 * 2], "<i2").astype(float)
            rows.append((time.monotonic(), float(np.sqrt((x * x).mean()))))
    threading.Thread(target=go, daemon=True).start()
    room.jobs.append(p)
    time.sleep(.3)
    return rows


def talk():
    from terp.voice.tongue import Tongue
    text = "I opened the first page of your mail. There are three new messages from Priya, and one of them is about the invoice of last week. Should I read it to you?"
    for name in [v for v in ("lessac", "kokoro") if v in here] + ["espeak-ng"]:
        t = Tongue(dict(voice_name=name), note=lambda x: print("   note:", x))
        t.warm()
        t.up.wait(60)
        rows, begin, end, again = recorder(), [], [], 0
        for i in range(6):
            t0 = time.monotonic()
            t.say(text)
            while not (first := next((a for a, x in rows if a > t0 and x > 60), 0)) and time.monotonic() - t0 < 5:
                time.sleep(.002)
            begin.append(first - t0)
            time.sleep(1.1 + .23 * i)
            t1 = time.monotonic()
            said, rest = t.hush()
            time.sleep(.6)
            end.append(max([a for a, x in rows if x > 60 and a < t1 + .55], default=t1) - t1)
        print(f"  {t.engine.name}: first sound {np.median(begin) * 1000:.0f} ms after the text (worst {max(begin) * 1000:.0f}), silent {np.median(end) * 1000:.0f} ms after hush (worst {max(end) * 1000:.0f}). Cut at: {said[-40:]!r} | {rest[:30]!r}")
        t0 = time.monotonic()
        add = t.flow()
        for bit in re.findall(r"\S+\s*", text):
            add(bit)
            time.sleep(.03)
        add.end()
        while t.speaking or t.waiting:
            time.sleep(.01)
        loud = [a for a, x in rows if a > t0 and x > 60]
        gaps = max((b - a for a, b in zip(loud, loud[1:])), default=0)
        print(f"    as it is written: begins after {loud[0] - t0:.2f} s, all of it took {loud[-1] - t0:.1f} s, longest pause {gaps:.2f} s")
        t.close()


def call():
    from terp.voice.talk import Talk
    text = "I looked through your mail. There are three new messages from Priya, and one of them is about the invoice of last week. The second one asks whether you can come to dinner on Saturday. The third one is only a picture of a cat."
    who = other_voice("ryan" if "ryan" in here else "espeak-ng")
    for echo, leak in [(("off", False), ("off", True), ("auto", True))[int(i)] for i in os.environ.get("WAYS", "012")]:
        wire = room.load("module-loopback", "source=speakers.monitor", "sink=mouth", "latency_msec=30") if leak else ""
        if leak:                                        # the loudspeaker is softer in the microphone than somebody in front of it
            time.sleep(.3)
            n = room.do("list", "short", "sink-inputs").splitlines()[-1].split("\t")[0]
            room.do("set-sink-input-volume", n, "55%")
        got = Heard()
        t = Talk(dict(ears_model=settings_models[0], voice_name="lessac", echo=echo), **got.how())
        t.warm()
        t.ears.ready.wait(60)
        t.tongue.up.wait(60)
        t0 = time.monotonic()
        t.start()
        while not (t.mic and t.mic.open) and time.monotonic() - t0 < 5:
            time.sleep(.01)
        opened = time.monotonic() - t0
        time.sleep(1.5)
        t.say(text)
        while t.speaking or t.tongue.waiting:
            time.sleep(.05)
        time.sleep(2)
        alone = [x for _, x, _ in got.rows]
        print(f"  echo cancelling {'on' if t.cancel.module else 'off'}, loudspeaker {'in' if leak else 'not in'} the microphone (opened in {opened * 1000:.0f} ms): heard itself say {alone or 'nothing'}, cut itself off {len(got.cuts)} times")
        ok, quiet = 0, []
        for order in ("Stop.", "No, open the calendar instead.", "What time is it in Tokyo?"):
            got.cuts.clear()
            n = len(got.finals)
            t.say(text)
            time.sleep(3.2)
            raw, rate = who.sound(order, 1)
            began = time.monotonic()
            room.says(raw, rate)
            until = time.monotonic() + 6
            while len(got.finals) == n and time.monotonic() < until:
                time.sleep(.05)
            time.sleep(.5)
            stopped = next((a - began for a, s in got.states if a > began and s != "speaking"), None)
            print(f"    {order!r} over it -> {[x for _, x in got.finals[n:]]}, voice silent after {stopped if stopped is None else round(stopped, 2)} s, cut: {[(a[-30:], b[:30]) for _, a, b in got.cuts]}")
            t.hush()
            time.sleep(.5)
        t.close()
        time.sleep(.3)
        left = room.do("list", "short", "modules")
        print("    left behind:", [x for x in left.splitlines() if "terppilot" in x] or "nothing")
        if wire:
            room.do("unload-module", wire)


def trouble():
    from terp.voice import mic
    from terp.voice.talk import Talk
    print("  through", mic.tool(), mic.devices())
    got = Heard()
    t = Talk(dict(ears_model=settings_models[-1], voice="off", echo="off"), **got.how())
    t.warm()
    t.ears.ready.wait(60)
    t.start()
    time.sleep(1)
    room.do("set-source-mute", "test_mic", "1")
    time.sleep(3.6)
    print("  muted:", t.trouble, t.shown)
    room.do("set-source-mute", "test_mic", "0")
    time.sleep(.6)
    print("  and back:", repr(t.trouble), t.shown)
    room.do("unload-module", room.mic)
    time.sleep(1)
    print("  unplugged:", repr(t.trouble), t.shown, t.mic.used)
    room.mic = room.load("module-remap-source", "source_name=test_mic", "master=mouth.monitor")
    room.do("set-default-source", "test_mic")
    time.sleep(3)
    n = len(got.finals)
    if not t.mic.open:
        t.stop()
        t.start()
        time.sleep(1)
    raw, rate = other_voice("lessac" if "lessac" in here else "espeak-ng").sound("Play the next song.", 1)
    got.new.clear()
    room.says(raw, rate)
    got.new.wait(10)                                    # a PC with much to do takes its time
    print("  plugged in again:", t.shown, got.finals[n:])
    # push to talk, outside a call: only while the key is down
    t.stop()
    time.sleep(.3)
    n = len(got.finals)
    listening = lambda: len([x for x in room.do("list", "short", "source-outputs").splitlines() if x]) - base
    base = 0
    base = listening()
    t.press()
    time.sleep(.15)
    room.says(raw, rate)
    during = listening()
    got.new.clear()
    t.release()
    got.new.wait(10)
    time.sleep(.5)
    print("  key held:", got.finals[n:], "| microphone open while held:", during, "afterwards:", listening(), t.shown)
    for _ in range(6):                                  # quick double taps
        t.start()
        t.stop()
    time.sleep(1)
    print("  after six quick double taps the microphone is", "open" if listening() else "closed", t.shown)
    t.close()


if __name__ == "__main__":
    from terp.voice import ears, models
    here = models.installed("voice")
    settings_models = [os.environ["EARS"]] if os.environ.get("EARS") else ears.installed()[:1]
    what = [a for a in sys.argv[1:] if not a.startswith("-")] or ["hear", "talk", "call", "trouble"]
    room = Room("--pipewire" in sys.argv)
    try:
        room.hiss()
        if "--plain" in sys.argv:                       # without PulseAudio's programs: pw-record and pw-play
            from terp.voice import mic
            mic.pulse = lambda: ""
        for w in what:
            print(w)
            dict(hear=hear, talk=talk, call=call, trouble=trouble)[w]()
    finally:
        room.close()
