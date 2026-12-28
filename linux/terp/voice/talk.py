"""Ears and tongue together: a call. The user can talk over the voice, and the voice does not hear itself.

Three things keep the voice out of the microphone. The sound server takes it out, where it can (echo cancelling, only while a call is on). What
comes in is compared with how loud the voice just was. And what was heard is compared with the words that were just said.
"""
from __future__ import annotations

import collections
import difflib
import queue
import re
import threading
import time
from typing import Callable, Iterable

from .. import core
from ..words import is_stop, mandarin_stop
from . import ears as ears_
from . import mic as mic_
from . import tongue as tongue_
from .ears import words

DEFAULTS = dict(ears="local", ears_model="", ears_address="", ears_server_model="", ears_key="", voice="local", voice_name="", voice_address="", voice_server_model="", voice_key="",
                language="en", speed=100, voice_level=100, mic="", mode="free", barge=True, echo="auto")
DIGITS = {w: str(n) for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}
STOP = re.compile(r"(?:(?:no|nah|okay|ok|hey|oh|wait|terp|please|just|now) )*(?:stop|cancel|quiet|be quiet|shut up|hush|enough|hold on|wait|never ?mind|no|nope|stop (?:it|that|talking|reading|there)|that's enough)(?: (?:please|now|it|that|thanks|thank you|stop|terp))*")
# What "stop" was read as when it was said over the voice, from a loudspeaker. Alone, and loud, it is enough to be quiet, but it is no order.
NEARLY = re.compile(r"so|sup|top|tap|snap|step|stomp|dump|start|start ?up|stab|stub|stamp|stuff|style")
# What people say while somebody else talks. It asks for nothing.
NOD = re.compile(r"(?:(?:m+(?:h+m+)*h*|h+m+|uh+ ?huh+|ah|aha|oh|okay|ok|yeah|yep|yes|yup|right|cool|nice|great|wow|got it|i see|all ?right|sure|exactly|interesting|perfect)(?: |$))+")
# A key name, a singing voice or a preposition alone is weak evidence over playback.
AMBIGUOUS = {"alt": ("it",), "alto": ("es",), "para": ("es", "pt"), "pare": ("pt",)}


def not_own(heard: str, saying: str) -> str:
    """What is left of the heard words without the voice's own, that came back through the microphone. They come back with mistakes in them, so half of them
    in the right order is enough, and a word or two more is nobody else."""
    same = lambda text: [DIGITS.get(w, w) for w in words(text)]
    said, own = same(heard), same(saying)
    if not said or not own or STOP.fullmatch(" ".join(said)) and not set(said) & set(own):
        return heard
    known = set(own)                                    # "I look" is how "I looked" begins, and "invoices" is "invoice" once more
    if len(said) == 1 and said[0] in AMBIGUOUS:
        # Don't shorten a command into a common word ("Pare!" into "are").
        known = {w for w in known if len(w) >= len(said[0])}
    said = [w if w in known else next((o for o in own if len(w) > 2 and o.startswith(w)), None) or next(iter(difflib.get_close_matches(w, known, 1, .8)), w) for w in said]
    runs = [m for m in difflib.SequenceMatcher(None, own, said, autojunk=False).get_matching_blocks() if m.size > 1 or m.size and m.size == len(said)]
    if not runs or 2 * sum(m.size for m in runs) < len(said):
        near = difflib.SequenceMatcher(None, "".join(own), "".join(said), autojunk=False)       # "Priya Nair" comes back as "pre and air"
        same_ = sum(m.size for m in near.get_matching_blocks() if m.size > 2)
        return "" if len(said) > 2 and same_ > .75 * len("".join(said)) else heard
    parts, n, at = heard.split(), len(said) - runs[-1].b - runs[-1].size, len(heard.split())
    while at and n > 0:
        at -= 1
        n -= len(words(parts[at]))
    rest = " ".join(parts[at:])
    for k in (1, 2, 3):                                 # "... opened a second or... No."
        end = " ".join(parts[-k:])
        if len(parts[at:]) >= k and STOP.fullmatch(" ".join(words(end))):
            return end
    left = words(rest)
    return rest if len(left) > 3 or len(left) > 1 and ears_.ORDER.match(" ".join(left)) else ""


def asks_something(said: str) -> bool:
    """What is left of the voice after echo cancelling is read as a word or two that nobody said: "Later". Over the voice so few words count only if they are an order, a question or an answer."""
    n = len(said.split())
    return n > 2 or n > 1 and any(p.match(said) for p in (ears_.ORDER, ears_.ASKS)) or bool(ears_.SHORT.fullmatch(said))


class Echo:
    """Does the microphone hear the voice, or somebody else? The voice gets louder and softer in the microphone just as it does in the loudspeaker, a little later."""

    def __init__(self):
        self.mic: collections.deque = collections.deque(maxlen=60)       # (when, how loud) of the last 1.2 s
        self.onset: collections.deque = collections.deque(maxlen=15)  # unmuted frames since the previous phrase
        self.lately: collections.deque = collections.deque(maxlen=150)   # how loud the last 3 s were, to know the room
        self.gain, self.late, self.over = 0.0, 0.0, 0                     # how loud the voice comes back, how much later, and for how many moments something was louder than that

    def take(self, level: float) -> None:
        self.mic.append((time.monotonic(), level))
        self.lately.append(level)

    def alike(self, played: list) -> float:
        """How alike the two are, 0 to 1, at the delay where they are most alike."""
        np = ears_.np
        heard = list(self.mic)[-40:]
        if np is None or len(heard) < 20:
            return 0.0
        now, late_ = heard[-1][0], 0.0
        grid = np.arange(now - (len(heard) - 1) * .02, now + .001, .02)
        recent = [(t, x) for t, x in list(played)[-160:] if t > grid[0] - .8]
        if len(recent) < 20:                            # it has only just begun: nobody can tell yet
            return 1.0
        a = np.interp(grid, [t for t, _ in heard], [x for _, x in heard])
        ts, xs = np.array([t for t, _ in recent]), np.array([x for _, x in recent])
        best = 0.0
        a = np.log(a + 1e-3) - np.log(a + 1e-3).mean()
        for late in np.arange(0, .5, .02):
            b = np.log(np.interp(grid - late, ts, xs, left=0, right=0) + 1e-3)
            b = b - b.mean()
            size = float(np.sqrt((a * a).sum() * (b * b).sum()))
            same = float((a * b).sum()) / size if size else 0.0
            if same > best:
                best, late_ = same, float(late)
        if best > .6:                                   # so that was only the voice: now it is known how it sounds from here
            out = np.interp(grid - late_, ts, xs, left=0, right=0)
            on = out > .01
            if on.sum() > 8:
                self.gain, self.late = float(np.median(np.interp(grid, [t for t, _ in heard], [x for _, x in heard])[on] / out[on])), late_
        return best

    def above(self, level: float) -> bool:
        """Is this much louder than most of the last 3 s, the voice as it comes back included?"""
        return bool(self.lately) and level > 4 * sorted(self.lately)[len(self.lately) * 8 // 10] + .02

    def somebody(self, played: list) -> bool:
        """Something is much louder than the voice and the room can be from here, for a tenth of a second: somebody talks over it.
        Before the voice has reached the microphone there is only the room, and a fan alone must not count as somebody."""
        if not self.gain or not self.mic:
            return False
        at, level = self.mic[-1]
        mine = max((x for t, x in list(played)[-60:] if abs(t + self.late - at) < .07), default=0.0) * self.gain
        room = sorted(self.lately)[len(self.lately) // 8] if self.lately else 0.0       # as in ears.py: even while somebody talks there are gaps
        self.over = min(12, self.over + 1) if level > 2.0 * (mine + room) + .008 else max(0, self.over - 2)
        return self.over >= 5


class Cancel:
    """The sound server's own echo cancelling, for our voice only. It is there while a call is on. The user's default devices stay as they are."""
    EAR, MOUTH = "terppilot_ear", "terppilot_mouth"

    def __init__(self):
        self.module, self.source, self.lock = "", "", threading.Lock()

    def start(self, source: str = "") -> bool:
        server = mic_.pulse()
        if not server or mic_.tool() != "parec":
            return False
        with self.lock:
            if self.module:
                return True
            for x in mic_.run("pactl", "list", "short", "modules").splitlines():        # left over from one that crashed
                if self.EAR in x:
                    mic_.run("pactl", "unload-module", x.split("\t")[0])
            info = mic_.run("pactl", "info")
            field = lambda k: next((x.partition(": ")[2].strip() for x in info.splitlines() if x.startswith(k)), "")
            source, sink = source or field("Default Source"), field("Default Sink")
            if not source or not sink or source.endswith(".monitor") or sink == "auto_null":
                return False
            plain = [f"source_name={self.EAR}", f"sink_name={self.MOUTH}", f"source_master={source}", f"sink_master={sink}", "aec_method=webrtc", "source_properties=device.description=TerpPilot-microphone", "sink_properties=device.description=TerpPilot-voice"]
            args = "webrtc.noise_suppression=false webrtc.gain_control=false" if "pipewire" in server.casefold() else "noise_suppression=0 analog_gain_control=0 digital_gain_control=0"
            got = ""
            for more in ([f'aec_args="{args}"'], []):   # the models hear better without its other help
                got = got or mic_.run("pactl", "load-module", "module-echo-cancel", *plain, *more, wait=3).strip()
            self.module, self.source = got if got.isdigit() else "", source
            if self.module and (field2 := mic_.run("pactl", "get-default-source").strip()) != source and field2 == self.EAR:      # some sound servers make every new device the default one
                mic_.run("pactl", "set-default-source", source)
            if self.module and mic_.run("pactl", "get-default-sink").strip() == self.MOUTH:
                mic_.run("pactl", "set-default-sink", sink)
            return bool(self.module)

    def stop(self) -> None:
        with self.lock:
            module, self.module = self.module, ""
        if module:
            mic_.run("pactl", "unload-module", module)


class Talk:
    def __init__(self, settings: dict | None = None, heard: Callable[[str, bool], None] = lambda t, f: None, level: Callable[[float], None] | None = None, state: Callable[[str], None] | None = None,
                 note: Callable[[str], None] | None = None, cut: Callable[[str, str], None] | None = None, half: Callable[[str], None] | None = None,
                 captured: Callable[[str, bool, float], None] | None = None):
        self.settings = {**DEFAULTS, **(settings or {})}
        self.tell = dict(heard=heard, level=level, state=state, note=note, cut=cut, half=half, captured=captured)
        self.lock, self.turns = threading.RLock(), threading.Lock()
        self.live = self.muted = self.held = self.paused = self.cold_hold = False
        self.capture_done = False        # this call can finish its work but cannot hear a reply
        self.capture_cutoff = time.monotonic()  # this voice cannot accept recordings from a previous one
        self.capture_origin: object | None = object()  # only this initial stream can share its creation tick
        self._release: threading.Timer | None = None
        self.trouble, self.shown, self.doing, self.levelled = "", "off", "", 0.0
        self.echo, self.cancel, self.before = Echo(), Cancel(), collections.deque(maxlen=20)
        self.mic: mic_.Mic | None = None
        self.answers = 0                                # push to talk outside a call: it is closed again after so many sentences
        self.closed, self.held_at, self.count = False, 0.0, 0
        self.fooled = 0                                 # how often it held still in this answer, and it was nobody
        self.alarms: collections.deque = collections.deque(maxlen=3)     # when that was, in this call, and whether it was a mere "yeah"
        self.doubt: tuple[float, bool] | None = None    # it goes on, but what it held still for is still being read: the same two, for the alarms
        self.wary = False                               # too often: until the call ends, only "stop" counts while it talks
        self.stop_at = 0.0                              # when "stop" was heard over the voice, until it is clear whether that was all
        self.top = 0.0                                  # how loud the loudest moment was of what is being heard
        self.out: queue.Queue = queue.Queue()
        threading.Thread(target=self._hand_over, name="voice-events", daemon=True).start()
        self.line: queue.Queue = queue.Queue()          # opening and closing take their turns: a quick double tap must not open twice, or leave the microphone on
        threading.Thread(target=self._in_turn, name="voice-turns", daemon=True).start()
        self._new_ears()
        self._new_tongue()

    # ---- to whoever uses it, always from the same thread, so that nobody here ever waits for the app

    def _send(self, what: str, *more) -> None:
        if self.tell.get(what):
            self.out.put((what, more))

    def _hand_over(self) -> None:
        while (got := self.out.get()) is not None:
            try:
                self.tell[got[0]](*got[1])
            except Exception as e:
                self.failed = repr(e)[:300]

    def _in_turn(self) -> None:
        while (job := self.line.get()) is not None:
            try:
                job()
            except Exception as e:
                self.failed = repr(e)[:300]
                self._note(f"The sound did not work: {core.flat(str(e)).rstrip('.')}." if isinstance(e, core.Down) else "The sound did not work. Look at the sound settings, then call me again.")

    def _note(self, text: str) -> None:
        self._send("note", text)

    def _new_ears(self) -> None:
        def heard(text: str, final: bool) -> None:
            if self.ears is ears and not self.closed:
                self._heard(text, final, ears.began)

        def note(text: str) -> None:
            if self.ears is not ears or self.closed:
                return
            self._note(text)
            if self._local_failure():
                # A call may have started while the local model was loading.
                self._shut_mic()
                self.line.put(self._close)
                self._show()
        self.ears = ears = ears_.Ears(heard, self.settings, self._begins, self._nothing, note, lambda: self._do("reading"), self._spotted)

    def _local_failure(self) -> bool:
        return self.settings["ears"] == "local" and bool(self.ears.failed)

    def _new_tongue(self) -> None:
        self.tongue = tongue_.Tongue(self.settings, self._talks, self._silent, lambda x: self._level(x, True), self._note)
        if self.cancel.module:
            self.tongue.speaker.sink = Cancel.MOUTH

    def _do(self, what: str) -> None:
        self.doing = what
        self._show()

    def _show(self) -> None:
        on = self.live or self.held or self.answers
        trouble = "" if self.trouble == "retrying" else self.trouble  # a reconnect need not hang up
        s = ("speaking" if self.tongue.speaking and not self.paused else "off" if not on else "trouble" if trouble and trouble != "muted" else "muted" if self.muted or trouble else
             "loading" if not self.ears.ready.is_set() and self.ears.up else self.doing or "listening")
        if on and self._local_failure():
            s = "trouble"
        with self.lock:
            if s == self.shown:
                return
            self.shown = s
            self._send("state", s)

    def _level(self, x: float, voice: bool = False) -> None:
        now = time.monotonic()
        if voice != self.tongue.speaking or now - self.levelled < .045:
            return
        self.levelled = now
        self._send("level", min(1.0, (x * 6) ** .6))

    # ---- what the app calls

    @property
    def speaking(self) -> bool:
        return self.tongue.speaking

    @property
    def pending(self) -> bool:
        """There is something to say, although it may not be heard yet."""
        return bool(self.tongue.waiting)

    @property
    def can_hear_reply(self) -> bool:
        """A held command can finish even when the call cannot hear a spoken answer."""
        return not self.capture_done and not self.ears.detector_failed

    def _retire_capture(self) -> None:
        self.capture_origin = None
        self.capture_cutoff = time.monotonic()

    def current_reply(self, began: float) -> bool:
        """Check at approval time. A newer utterance can already be waiting in either event queue."""
        with self.lock:
            return (self.live and self.can_hear_reply and not self.muted and not self.trouble
                    and self.capture_cutoff < began and self.ears.began <= began)

    def warm(self) -> None:
        """Loads the models. The microphone stays closed."""
        if self.settings["ears"] != "off":
            self.ears.warm()
        self.tongue.warm()

        def wait():
            self.ears.ready.wait(60)
            self._show()
        threading.Thread(target=wait, daemon=True).start()

    def start(self) -> None:
        if self.live or self.closed:
            return
        self.capture_done = False
        self.live, self.muted, self.trouble, self.doing, self.wary = True, False, "", "", False
        self.alarms.clear()
        self.doubt = None
        if self.ears.detector_failed:       # the model may already have warmed up before this call
            self._note(ears_.DETECTOR_FAILURE + " " + ears_.DETECTOR_HELP)
        self.warm()
        self._show()
        self.line.put(self._open)

    def stop(self) -> None:
        with self.lock:
            self._release = None
            self.live = self.held = self.cold_hold = False
            self.capture_done = False
            self.answers = 0
        self.trouble = self.doing = ""
        self.tongue.hush()
        self.paused = False
        self._shut_mic()                                # at once, and not when its turn comes
        self.line.put(self._close)
        self._show()

    def close(self) -> None:
        self.stop()
        self.closed = True
        self.line.put(None)
        self.ears.close()
        self.tongue.close()
        self._shut_mic()
        self.cancel.stop()
        self.out.put(None)

    def say(self, text: str, whole: bool = False) -> None:
        self.tongue.say(text, whole)

    def flow(self) -> tongue_.Flow:
        return self.tongue.flow()

    def hush(self) -> str:
        self.paused = False
        return self.tongue.hush()[1]

    def mute(self, on: bool = True) -> None:
        self.muted = bool(on)
        if on:
            self.discard()
        self._show()

    def discard(self) -> None:
        """Forget this phrase without closing a hands-free call."""
        with self.lock:
            stream = getattr(self, "mic", None)
            if hasattr(stream, "discard"):
                stream.discard()
            self.before.clear()
            self.echo.onset.clear()
            self.top = 0.0
            self.ears.reset()
            self.stop_at = 0.0
            self.doing = ""
        self._show()

    def expect(self, names: Iterable[str]) -> None:
        self.ears.expect(names)

    def press(self) -> None:
        """The key is held: everything counts until release(), however long the pauses are."""
        with self.lock:
            if self.closed or self.held and self._release is None:
                return
            self._release = None
            if not self.live and not self.held:
                self.answers += 1
            self.held, self.doing, self.cold_hold = True, "hearing", False
        self._cut_in()
        self.ears.warm()
        self.ears.reset()
        for frame, at in list(self.before):             # people begin to talk while they press
            self.ears.feed(frame, at)
        self.ears.hold(True)
        if not self.live:
            self.line.put(self._open)
        self._show()

    def release_hold(self) -> None:
        """The shortcut was held, so a slow first read need not keep capturing."""
        self.release(pushed=True)

    def release(self, pushed: bool = False) -> None:
        def later():                                    # and let go on the last word
            stream = None
            with self.lock:
                if self._release is timer:
                    self._release = None
                    self.held = False
                    if pushed and self.cold_hold:
                        # Stop just this capture. _shut_mic would also discard
                        # the held audio still waiting for its first read.
                        self.capture_done = True
                        stream = self.mic
                        self.before.clear()
                    self.ears.hold(False, tapped=not pushed)
            if stream:
                stream.stop()
        with self.lock:
            if not self.held or self._release is not None:
                return
            # Keep the longer wait through both warm-up and the first read.
            # A silent hold needs neither and is released by _nothing.
            self.cold_hold = self.settings["ears"] == "local" and not self.ears.ready.is_set()
            self._release = timer = threading.Timer(.18, later)
        timer.start()

    def change(self, **settings) -> None:
        old, self.settings = self.settings, {**self.settings, **settings}
        new = {k for k in self.settings if self.settings[k] != old.get(k)}
        if new & {"ears", "ears_model", "ears_address", "ears_server_model", "ears_key", "language"}:
            names, was = self.ears.names, self.ears
            with self.lock:
                self._retire_capture()
                self._new_ears()
            self.ears.names = names
            was.close()
            if was.up or self.live:
                self.warm()
        if new & {"voice", "voice_name", "voice_address", "voice_server_model", "voice_key", "language"}:
            self.tongue.close()
            self._new_tongue()
            self.tongue.warm()
        self.tongue.settings = self.ears.settings = self.settings
        if new & {"mic", "echo", "ears"} and self.live:
            self.line.put(self._close_all)
            self.line.put(self._open)

    # ---- the microphone

    def _wanted(self) -> bool:
        return (self.live or self.held or bool(self.answers)) and not self.capture_done and self.settings["ears"] != "off" and not self._local_failure()

    def _open(self) -> None:
        with self.turns:
            if not self._wanted() or self.mic and self.mic.open:
                return
            device = self.settings["mic"]
            if self.live and self.settings["echo"] != "off" and self.settings["voice"] != "off" and self.cancel.start(device):
                device = Cancel.EAR
                self.tongue.speaker.sink = Cancel.MOUTH

            def frame(data: bytes) -> None:
                with self.lock:
                    if self.mic is stream and stream.open and self._wanted():
                        self._frame(data, getattr(stream, "frame_end", time.monotonic()))

            def trouble(kind: str, text: str) -> None:
                with self.lock:
                    if self.mic is stream and stream.open and self._wanted():
                        self._trouble(kind, text)

            with self.lock:
                if not self._wanted():                  # released during echo setup
                    return
                self.mic = stream = mic_.Mic(frame, trouble, device)
                # Validate the read and deliver it under the same lock as discard.
                stream.delivery_lock = self.lock
                stream.start()
            if not self._wanted():                      # hung up meanwhile
                stream.stop()

    def _shut_mic(self) -> None:
        m = self.mic
        if m:
            with self.lock:
                self._retire_capture()
            m.stop()
        self.before.clear()
        self.echo.onset.clear()
        self.top = 0.0
        self.ears.reset()

    def _close(self) -> None:
        if not self._wanted():
            self._close_all()

    def _close_all(self) -> None:
        with self.turns:
            self._shut_mic()
            self.tongue.speaker.sink = ""
            self.cancel.stop()

    def _trouble(self, kind: str, text: str) -> None:
        # Playback can hide the state change. Revoke before notifying the app.
        self.trouble = kind
        if kind:
            self._retire_capture()
        if text:
            self._note(text)
        if kind:
            self.discard()
        else:
            self._show()

    def _frame(self, frame: bytes, at: float | None = None) -> None:
        if at is None:
            at = time.monotonic()
        x = mic_.loudness(frame) if ears_.np is None else tongue_.loud(frame)
        self.echo.take(x)
        if self.muted:
            return
        self._level(x)
        if self.held or self.settings["mode"] != "push" and self.live:
            self.echo.onset.append(x)
            if self.doing == "hearing":
                self.top = max(self.top, x)
            self.ears.feed(frame, at)
            self.count += 1
            if self.count % 12 == 0 and self.tongue.speaking and not self.paused and self.echo.over == 0:
                self.echo.alike(self.tongue.speaker.played)         # keeps learning how the voice sounds from here
            self._over_it()
            if not self.held:
                self.before.append((frame, at))
        else:
            self.before.append((frame, at))

    def _over_it(self) -> None:
        """While the voice talks and comes back through the microphone, a phrase never ends, and is a mix of two. So when somebody is louder it begins anew, with them alone."""
        if self.stop_at and time.monotonic() - self.stop_at > .35:
            began = self.ears.began or self.stop_at
            self.stop_at = 0.0
            if self.paused and self.ears.still >= 5:    # the voice holds still, and nobody says more: that was the whole order
                self.ears.reset()
                return self._heard("Stop.", True, began)
        if self.paused:
            if self.ears.talking or self.doing == "reading":
                self.held_at = time.monotonic()
            elif time.monotonic() - self.held_at > 1:   # it was nothing
                self._go_on()
                self._show()
        elif self._gives_way() and self.echo.somebody(self.tongue.speaker.played):
            self._nobody()
            if self.wary:                             # settling that sound was the third alarm
                return
            self.echo.over = 0
            self.held_at, self.paused = time.monotonic(), True
            self.tongue.pause(True)
            self.ears.reset()
            for frame, at in list(self.before)[-14:]:
                self.ears.feed(frame, at)

    def _gives_way(self) -> bool:
        """Does it hold still for a mere sound? Not a third time in one answer when it was nobody twice: it would begin again and again. Words and "stop" still end it."""
        return self.tongue.speaking and self.settings["barge"] and not self.wary and not self.held and self.fooled < 2

    # ---- who said that?

    def _own(self) -> str:
        """The voice's words that may still be in the microphone."""
        return self.tongue.recent(max(1.5, time.monotonic() - self.ears.began + .5))

    def _begins(self) -> None:
        self.doing = "hearing"
        self.top = max(list(self.echo.onset), default=0.0)
        if self._gives_way() and self.echo.alike(self.tongue.speaker.played) < .6:
            self._nobody()
            if not self.wary:
                self.held_at, self.paused = time.monotonic(), True
                self.tongue.pause(True)
        self._show()

    def _spotted(self) -> None:
        """Somebody said "stop" while the voice talks, and it was not the voice. It is quiet at once, and in a moment it is seen whether more follows."""
        if self.tongue.speaking and not self.held and "stop" not in words(self._own()):
            self.stop_at = self.held_at = time.monotonic()
            self.paused = True
            self.tongue.pause(True)
            self._show()

    def _go_on(self, nod: bool = False, final: bool = True) -> None:
        """It was nobody, or somebody who only nods. Its own voice often comes back as "Yeah." too, so that counts, but never alone.
        A word that is still being read can turn into another: "Start." and then "Stop.". So that only counts once it is final."""
        if self.paused:
            self.paused = False
            # Reserve the hold in this answer. A late final must not spend a
            # hold in the next answer, where _talks has reset the count.
            if not self.doubt:
                self.fooled += 1
            self.doubt = time.monotonic(), nod
            self.tongue.pause(False)
        elif final and self.doubt:
            self.doubt = self.doubt[0], nod
        if final:
            self._nobody()

    def _nobody(self) -> None:
        """What it last held still for was a false alarm, if that is not counted yet."""
        if not self.doubt:
            return
        self.alarms.append(self.doubt)
        self.doubt = None
        if not self.wary and len(self.alarms) == self.alarms.maxlen and self.alarms[-1][0] - self.alarms[0][0] < 120 and not all(n for _, n in self.alarms):
            self.wary = True
            self._note("I have trouble hearing you while I talk. Until you hang up, only “stop” or the Stop button interrupts me. Headphones help. So can the sound check under Settings, Voice.")

    def _nothing(self) -> None:
        self.cold_hold = False
        self._go_on()
        self._over()

    def _over(self) -> None:
        self.doing, self.top = "", 0.0
        self.echo.onset.clear()
        if self.answers and not self.held:
            self.answers -= 1
            if not self.live and not self.answers:
                self.line.put(self._close)
        self._show()

    def _cut_in(self) -> None:
        """The user talks, so the voice does not."""
        self.paused = False
        if self.tongue.waiting:
            said, rest = self.tongue.hush()
            if rest:
                self._send("cut", said, rest)

    def _began_over(self) -> bool:
        """Did what is heard now begin while the voice talked? Then most of it can be the voice."""
        said = self.tongue.spoken
        return bool(said) and (not said[-1][0] or self.ears.began < said[-1][0] + .1)

    def _nearly_stop(self, text: str, own: str) -> bool:
        """Was that a "stop" that the voice from the loudspeaker has spoilt? Not after a question, where one word can be the answer."""
        said = " ".join(words(text))
        return bool(not self.wary and NEARLY.fullmatch(said) and self.tongue.speaking
                    and "?" not in text and "?" not in own and said not in words(own)
                    and self.settings["language"] in ("en", "") and self.echo.above(self.top))

    def _heard(self, text: str, final: bool, began: float | None = None) -> None:
        during = bool(self.tongue.waiting) and not self.held
        self.stop_at = 0.0 if final else self.stop_at
        own = "" if self.held else self._own()
        # The reader may say "startup" and be transcribed as "start up", or vice versa.
        startup_echo = (during and own and "?" not in own and self.settings.get("language") in ("en", "")
                        and " ".join(words(text)) in ("startup", "start up")
                        and re.search(r"\bstart ?up\b", " ".join(words(own))))
        if final and during and not startup_echo and self._nearly_stop(text, own):
            self.doubt = None
            self._cut_in()
            self._over()
            return
        left = "" if startup_echo else not_own(text, own) if own else text
        said = " ".join(words(left))
        stop = bool(STOP.fullmatch(said))
        command = mandarin_stop(left)
        if command or (during or own) and left and not stop and is_stop(left):
            if not final:                                 # 取消 may become 取消订阅 (unsubscribe)
                return
            # Never promote a fragment of a longer sentence. Chinese playback may
            # contain the entire command inside a single unspaced word.
            language = self.settings.get("language")
            if (left != text or command and command in "".join(words(own))
                    or said in AMBIGUOUS and language and language not in AMBIGUOUS[said]):
                left = ""
            else:
                stop = True
        if during and said and not stop and (not self.settings["barge"] or NOD.fullmatch(said) and "?" not in own):
            left = ""
        elif self.wary and own and not stop and self._began_over():
            left = ""
        elif own and "?" not in own and not stop and not asks_something(said):
            left = ""
        if not left:
            if final or during and own and self.paused:
                self._go_on(bool(NOD.fullmatch(said)), final)
            if final:
                self._over()
            return
        if (final or stop) and self.doubt:
            if self.fooled:
                self.fooled -= 1                        # release this answer's provisional hold
            self.doubt = None
        if during and (final or stop or len(said.split()) > 1):
            self._cut_in()
        if began is not None and self.tell.get("captured"):
            self._send("captured", left, final, began)
        else:
            self._send("heard", left, final)
            if not final:
                self._send("half", left)
        if final:
            self._over()

    def _talks(self) -> None:
        self.ears.soon, self.fooled = True, 0
        self._show()

    def _silent(self) -> None:
        self.paused = self.ears.soon = False
        self._show()
