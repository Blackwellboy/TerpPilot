"""For people who do not see the bar, or cannot aim at it: a screen reader that runs beside TerpPilot, and a yes or no with one key or a resting mouse. And for those who need longer to say something.

Beside a screen reader only one of the two may talk. "text": TerpPilot is silent, and every finished text goes to the screen reader, once and whole.
"voice": TerpPilot talks, and the screen reader is given nothing while a call is open. "auto" is "text" for as long as one runs.

The microphone hears a screen reader on loudspeakers as well as it hears him, and "Yes, do it, button" would be a yes. So the microphone rests for as
long as the reader can be heard, and where that cannot be found out, a spoken yes does not count. Looked at are only the names of the programs that run
and how loud the reader is, never what it says.
"""
import os
import threading
import time

import psutil

import dictate
import native
import words

READERS = {"nvda.exe": "NVDA", "narrator.exe": "Narrator", "jfw.exe": "JAWS"}
CHOICES = dict(reader=("auto", "text", "voice", "off"), answer=("usual", "buttons", "key", "rest"), pace=(1, 2, 3, 4, 6),       # pace: seconds an answer is lit, or the mouse has to rest on it
               size=(100, 125, 150, 200), contrast=("usual", "strong"),        # how big TerpPilot itself is, in percent, and how clearly it stands out; see barsize.py
               patience=tuple(words.LONGER))           # how long he is waited for when he pauses, see words.extra
wants = dict(reader="auto", answer="usual", pace=2, press="F9", size=100, contrast="usual", patience="usual")
LAB = bool(os.environ.get("TERPPILOT_LAB") or os.environ.get("TERPPILOT_LAB"))       # a test takes no key away from whoever uses this PC
HOTKEY, QUIET, PATIENCE = 8, .4, 600        # the number of the one key; the pauses in speech; seconds a question stays open for somebody who needs longer


class Beside:
    """What is known about the screen reader now. heard: when it was last audible. near: would the microphone hear it?"""
    name, talks, heard, near, write = "", False, -1e9, True, ""         # write: the key that goes to the bar


beside = Beside()


def fits(name, value):
    return value in CHOICES[name] if name in CHOICES else name != "press" or bool(dictate.combo(value))


def use(settings):
    wants.update({k: settings[k] for k in wants if k in settings and fits(k, settings[k])})
    words.unhurried(wants["patience"])


def mode():
    want = wants["reader"]
    return "" if want == "off" else want if want != "auto" else "text" if beside.name else ""


def reads():
    """Is it the screen reader that says things?"""
    return mode() == "text"


def slow():
    """Does he need longer for an answer than somebody who looks at the card and says yes?"""
    return bool(mode()) or wants["answer"] in ("key", "rest") or wants["patience"] != "usual"


def manual(card):
    """Returning to spoken answers applies to the next card. A yes already on its way must not count."""
    return wants["answer"] != "usual" or bool(card and card.get("manual"))


def large():
    """How much bigger than usual its own words are: 1 to 2."""
    return wants["size"] / 100


def told():
    """For the windows. shut: the microphone rests, because it would hear the reader."""
    return dict(t="access", name=beside.name, mode=mode(), talks=beside.talks, shut=beside.talks and beside.near, **{k: wants[k] for k in ("answer", "pace", "press", "size", "contrast")})


def doubt(asked, began, others=False):
    """Why a spoken yes does not count here, in words for him, or nothing. asked: when the question was put; began: when he began to answer;
    others: somebody else than TerpPilot was heard from this PC just now, and speakers.py cannot say whether that was the screen reader."""
    if wants["answer"] == "key":
        return f"Only the key counts for a yes. Press {wants['press']} when Yes is marked."
    if wants["answer"] == "rest":
        return "A spoken yes does not count here. Rest the mouse on Yes."
    if beside.near and beside.name and beside.heard > began - .2:           # not near: headphones
        return "I heard the screen reader there. Say it again when it is quiet."
    if others and beside.name or beside.near and (reads() or beside.name and not mode()) and beside.heard < asked:       # it was given the question, and nothing shows when it talks
        return f"I cannot tell you from the screen reader. Press {beside.write or 'the keyboard button on the bar'}, then Alt + Y for yes."
    return ""


# ---- which one runs, and is it talking --------------------------------------------
def loud(pids):
    """A way to ask whether one of these programs, or one they started, can be heard. And does it come out where the microphone hears it?"""
    from pycaw.api.endpointvolume import IAudioMeterInformation
    from pycaw.utils import AudioUtilities
    import habits
    family = set(pids)
    for _ in range(2):
        family |= {pid for pid, parent, _ in habits.programs() if parent in family}
    meters = [s._ctl.QueryInterface(IAudioMeterInformation) for s in AudioUtilities.GetAllSessions() if s.ProcessId in family]
    form = AudioUtilities.GetSpeakers().properties.get("{1DA5D803-D492-4EDD-8C23-E0C0FFEE7F0E} 0")
    return lambda: any(m.GetPeakValue() > .001 for m in meters), form not in (3, 5)         # headphones, headset


def running():
    return psutil.pids()


def called(pid):
    try:
        return psutil.Process(pid).name().lower()
    except psutil.Error:
        return ""


class Watch(threading.Thread):
    """Which screen reader runs, looked up every three seconds. While the microphone is open, whether it is talking, twenty times a second."""

    def __init__(self, push, listens, over):
        super().__init__(daemon=True)
        self.push, self.listens, self.over, self.known, self.meter = push, listens, over, {}, None
        self.next = self.fresh = 0.0

    def run(self):
        import comtypes
        comtypes.CoInitialize()
        while not self.over.wait(max(.25, self.next - time.monotonic()) if not beside.name else .05 if self.listens() else .25):        # with no reader there is nothing to do before the next look for one
            try:
                self.turn(time.monotonic())
            except Exception:                   # the sound service is starting anew, or a program is just closing: the next turn asks again
                self.meter, beside.near = None, True
                self.talk(False)

    def turn(self, now):
        if now >= self.next:
            self.next = now + 3
            self.look()
        if not (beside.name and self.listens()):
            self.meter = None
            return self.talk(False)
        if self.meter is None or now >= self.fresh:             # it may have begun to use another way out
            self.fresh = now + 3
            self.meter, beside.near = loud([p for p, n in self.known.items() if n in READERS])
        if self.meter():
            beside.heard = time.perf_counter()
        self.talk(time.perf_counter() - beside.heard < QUIET)

    def look(self):
        now = set(running())
        self.known = {p: n for p, n in self.known.items() if p in now} | {p: called(p) for p in now - self.known.keys()}       # only the new ones are asked for their name
        name = next((READERS[n] for n in self.known.values() if n in READERS), "")
        if name != beside.name:
            beside.name, self.meter = name, None
            tell(self.push)
            if name and wants["reader"] == "auto":
                self.push(t="note", text=f"{name} is running, so it reads and I stay quiet")

    def talk(self, on):
        if on != beside.talks:
            beside.talks = on
            self.push(**told())


def tell(push):
    push(**told())
    push(t="shell", do="reader", on=bool(mode()))


# ---- one key for yes and no ---------------------------------------------------------
def register(keys):
    return LAB or bool(native.u.RegisterHotKey(None, HOTKEY, keys[0] | 0x4000, keys[1]))


def free(name):
    """Can this key be had, or does another program own it?"""
    ok = register(dictate.combo(name))
    ok and not LAB and native.u.UnregisterHotKey(None, HOTKEY)
    return ok


class Press(threading.Thread):
    """The one key, taken only for as long as a question is open. What it means then, the bar knows: it shows which answer is marked.
    of: the question's own number, so that no other message can pass for this key."""

    def __init__(self, over, push, of):
        super().__init__(daemon=True)
        self.over, self.push, self.of, self.id = over, push, of, 0
        self.start()

    def run(self):
        m = native.w.MSG()
        native.u.PeekMessageW(native.c.byref(m), None, 0, 0, 0)         # from here on messages reach it
        self.id = native.k.GetCurrentThreadId()
        if not register(dictate.combo(wants["press"])):
            return self.push(t="onekey", of=self.of, lost=True)
        while not self.over.wait(.02):
            while native.u.PeekMessageW(native.c.byref(m), None, 0, 0, 1):
                if m.message == 0x312:
                    self.push(t="onekey", of=self.of)
        LAB or native.u.UnregisterHotKey(None, HOTKEY)
