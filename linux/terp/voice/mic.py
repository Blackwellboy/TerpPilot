"""The microphone: 16,000 samples a second, one channel, 20 ms at a time. It is open between start() and stop(), and never otherwise.

It goes through whatever program the PC has: parec (PulseAudio, and PipeWire's own stand-in for it), pw-record (PipeWire), arecord (ALSA), or
the Python package sounddevice. Nothing that is heard is written to a disk.
"""
from __future__ import annotations

import array
import json
import os
import select
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

RATE, FRAME = 16000, 320                # 20 ms
BYTES = FRAME * 2
AGAIN = (.1, .3) + (.5,) * 8            # headphones in or out, a sound server that restarts: it is opened again after so many seconds
STUCK, SILENT = 2.0, 2.5                # seconds without any sound data, and with nothing but zeros in it

GONE = "The microphone went away. Plug it in, then start again."
NONE = "No microphone found. Plug one in, then try again."
MUTED = "The microphone is muted. Unmute it in the sound settings, or with the key on the keyboard."
QUIET = "The microphone sends only silence. Look at the sound settings, whether the right one is chosen."
TAKEN = "Another program holds the microphone, so I cannot use it. Close that one, then try again."
SHUT = "This system does not let me use the microphone."
NO_TOOL = "I cannot reach a microphone here. Install pulseaudio-utils, pipewire-bin or alsa-utils, then try again."


@dataclass(frozen=True)
class Device:
    name: str                           # for settings["mic"]
    title: str                          # for people
    default: bool = False


def run(*cmd: str, wait: float = 2) -> str:
    """What a small program prints, or "" if it is not there, fails or hangs."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=wait, stdin=subprocess.DEVNULL, env={**os.environ, "LC_ALL": "C.UTF-8"})
        return r.stdout if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def pulse() -> str:
    """The sound server's name if it talks PulseAudio, also when it is PipeWire. Else ""."""
    return next((x.partition(":")[2].strip() for x in run("pactl", "info").splitlines() if x.startswith("Server Name:")), "") if shutil.which("pactl") else ""


def pipewire() -> bool:
    at = os.environ.get("PIPEWIRE_RUNTIME_DIR") or os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return (Path(at) / "pipewire-0").is_socket()


def tool() -> str:
    """The first way to the microphone that works here."""
    if shutil.which("parec") and pulse():
        return "parec"
    if shutil.which("pw-record") and pipewire():
        return "pw-record"
    if shutil.which("arecord") and "card " in run("arecord", "-l"):
        return "arecord"
    try:
        import sounddevice as sd
        return "sounddevice" if any(d["max_input_channels"] > 0 for d in sd.query_devices()) else ""
    except Exception:                   # not installed, or no PortAudio
        return ""


def devices() -> list[Device]:
    """Every microphone. What only listens to a loudspeaker is left out."""
    how = tool()
    if how == "parec":
        first = run("pactl", "get-default-source").strip()
        rows = [x.split("\t") for x in run("pactl", "list", "short", "sources").splitlines()]
        titles, name = {}, ""
        for x in run("pactl", "list", "sources").splitlines():
            key, _, value = x.strip().partition(": ")
            name = value if key == "Name" else name
            if key == "Description":
                titles[name] = value
        return [Device(r[1], titles.get(r[1], r[1]), r[1] == first) for r in rows if len(r) > 1 and not r[1].endswith(".monitor") and "terppilot" not in r[1]]
    if how == "pw-record":
        try:
            dump = json.loads(run("pw-dump", wait=4) or "[]")
        except ValueError:
            dump = []
        first, out = "", []
        for o in dump:
            for m in o.get("metadata") or []:
                if m.get("key") == "default.audio.source" and isinstance(m.get("value"), dict):
                    first = m["value"].get("name", "")
        for o in dump:
            p = (o.get("info") or {}).get("props") or {}
            if str(p.get("media.class", "")).startswith("Audio/Source") and "terppilot" not in str(p.get("node.name")):
                out.append(Device(str(p.get("node.name")), str(p.get("node.description") or p.get("node.name")), p.get("node.name") == first))
        return out
    if how == "arecord":
        out = [Device("default", "Default", True)]
        for x in run("arecord", "-l").splitlines():
            if x.startswith("card ") and ", device " in x:
                card, dev = x.split(",", 1)
                out.append(Device(f"plughw:{card.split()[1].rstrip(':')},{dev.split()[1].rstrip(':')}", x.partition("[")[2].partition("]")[0] or x))
        return out
    if how == "sounddevice":
        import sounddevice as sd
        first = sd.default.device[0]
        return [Device(d["name"], d["name"], i == first) for i, d in enumerate(sd.query_devices()) if d["max_input_channels"] > 0]
    return []


def is_muted(device: str = "") -> bool:
    if shutil.which("pactl"):
        return "yes" in run("pactl", "get-source-mute", device or "@DEFAULT_SOURCE@")
    return "MUTED" in run("wpctl", "get-volume", "@DEFAULT_AUDIO_SOURCE@") if shutil.which("wpctl") else False


def loudness(frame: bytes) -> float:
    """0 to 1, the root mean square."""
    a = array.array("h", frame)
    return (sum(x * x for x in a) / max(1, len(a))) ** .5 / 32768


class Mic:
    """on_frame(bytes) gets 20 ms at a time, on its own thread. on_trouble(kind, text): "" when it is well again, "muted", "silent" or "retrying" while it goes on, and "gone", "taken" or "none" when it has given up."""

    def __init__(self, on_frame: Callable[[bytes], None], on_trouble: Callable[[str, str], None] = lambda kind, text: None, device: str = "", *, pinned: bool = False):
        self.on_frame, self.on_trouble, self.device = on_frame, on_trouble, device
        self.pinned = pinned
        self._batch = object()
        self.delivery_lock = threading.RLock()  # Talk shares its lock before start()
        self.frame_end = 0.0             # monotonic time of the last sample, before any queues
        self.lock, self.job, self.trouble, self.used = threading.Lock(), None, "", ""

    @property
    def open(self) -> bool:
        return bool(self.job and not self.job[0].is_set())

    def start(self) -> None:
        with self.lock:
            if self.open:
                return
            end = threading.Event()
            t = threading.Thread(target=self._loop, args=(end,), name="microphone", daemon=True)
            self.job, self.trouble = (end, t), ""
            t.start()

    def stop(self) -> None:
        """When this returns, nothing listens."""
        with self.lock:
            job, self.job = self.job, None
        if job:
            job[0].set()
            if job[1] is not threading.current_thread():
                job[1].join(2)

    def discard(self) -> None:
        """Retire a pending recorder read, including any unfinished frame."""
        with self.delivery_lock:
            self._batch = object()

    def command(self, how: str, device: str) -> list[str]:
        """The program that writes the sound to its output."""
        if how == "parec":
            return ["parec", "--raw", f"--rate={RATE}", "--channels=1", "--format=s16le", "--latency-msec=20", "--process-time-msec=10", "--client-name=TerpPilot", "--stream-name=Listening", *([f"--device={device}"] if device else [])]
        if how == "pw-record":
            return ["pw-record", f"--rate={RATE}", "--channels=1", "--format=s16", "--latency=20ms", "--media-role=Communication", *([f"--target={device}"] if device else []), "-"]
        return ["arecord", "-q", "-t", "raw", "-f", "S16_LE", "-r", str(RATE), "-c", "1", "--buffer-time=200000", "--period-time=20000", "-D", device or "default"]

    def _tell(self, kind: str, text: str = "") -> None:
        if kind != self.trouble:
            self.trouble = kind
            self.on_trouble(kind, text)

    def _loop(self, end: threading.Event) -> None:
        try:
            tries, device = 0, self.device
            # A sound check measures a specific Pulse source and its echo
            # reference. Retrying with a different device invalidates both.
            if self.pinned:
                why = self._program(end, "parec", device) if device else ("none", NONE)
                if not end.is_set():
                    self._tell(*why)
                return
            while not end.is_set():
                how = tool()
                if device and how and tries:            # the one that was chosen is not there any more: any other is better than none
                    device = device if any(d.name == device for d in devices()) or "terppilot" in device else ""
                began = time.monotonic()
                why = (self._sounddevice if how == "sounddevice" else self._program)(end, how, device) if how else ("none", NO_TOOL if not any(map(shutil.which, ("parec", "pw-record", "arecord"))) else NONE)
                if end.is_set():
                    return
                tries = 0 if time.monotonic() - began > 10 else tries
                if tries >= len(AGAIN) or why[0] == "taken" and tries > 3:
                    return self._tell(*why)
                if self.frame_end:                # a replacement stream cannot finish an old answer
                    self._tell("retrying")
                end.wait(AGAIN[tries])
                tries += 1
        finally:
            end.set()

    def _program(self, end: threading.Event, how: str, device: str) -> tuple[str, str]:
        if how == "parec" and not device and "Default Source: " in (info := run("pactl", "info")):
            name = info.partition("Default Source: ")[2].partition("\n")[0].strip()
            if name.endswith(".monitor") or name in ("", "auto_null", "n/a"):       # with no microphone at all, the "default" is what the loudspeaker plays
                return "none", NONE
        try:
            p = subprocess.Popen(self.command(how, device), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0, start_new_session=True)
        except OSError:
            return "none", NO_TOOL
        self.used = f"{how} {device}".strip()
        rest, watch, batch = b"", Zeros(self, device), self._batch
        try:
            fd, last = p.stdout.fileno(), time.monotonic()
            while not end.is_set():
                ready, _, _ = select.select([fd], [], [], .1)
                if not ready:
                    if time.monotonic() - last > STUCK:
                        return "gone", GONE
                    continue
                if batch is not self._batch:
                    rest, batch = b"", self._batch
                got = os.read(fd, 65536)
                if not got:
                    break
                last = time.monotonic()
                if batch is not self._batch:
                    continue
                rest += got
                while len(rest) >= BYTES and batch is self._batch and not end.is_set():
                    frame, rest = rest[:BYTES], rest[BYTES:]
                    with self.delivery_lock:
                        if batch is not self._batch or end.is_set():
                            break
                        self.frame_end = last - len(rest) / (2 * RATE)   # a single read may contain many frames
                        watch.see(frame)
                        if batch is self._batch and not end.is_set():
                            self.on_frame(frame)
        finally:
            p.kill()
            said = p.communicate(timeout=2)[1] if not p.stderr.closed else b""
        said = (said or b"").decode(errors="replace").casefold()
        if "busy" in said:
            return "taken", TAKEN
        if "denied" in said or "not permitted" in said:
            return "none", SHUT
        return ("none", NONE) if "no such" in said else ("gone", GONE)

    def _sounddevice(self, end: threading.Event, how: str, device: str) -> tuple[str, str]:
        import sounddevice as sd
        watch, last = Zeros(self, device), [time.monotonic()]

        # A retry reuses this Mic and its stop event, but not this callback.
        active = True

        def take(data, frames, when, status):
            if not active or end.is_set():
                return
            batch = self._batch
            last[0] = time.monotonic()
            lag = when.currentTime - when.inputBufferAdcTime - frames / RATE if when.inputBufferAdcTime else 0.0
            frame = bytes(data)
            with self.delivery_lock:
                if not active or end.is_set() or batch is not self._batch:
                    return
                self.frame_end = last[0] - max(0.0, lag)
                watch.see(frame)
                if batch is self._batch and not end.is_set():
                    self.on_frame(frame)
        self.used = f"{how} {device}".strip()
        try:
            with sd.RawInputStream(samplerate=RATE, blocksize=FRAME, channels=1, dtype="int16", device=device or None, latency="low", callback=take):
                while not end.wait(.1):
                    if time.monotonic() - last[0] > STUCK:
                        return "gone", GONE
        except Exception as e:
            return ("taken", TAKEN) if "busy" in str(e).casefold() or "unavailable" in str(e).casefold() else ("none", NONE)
        finally:
            with self.delivery_lock:
                active = False
        return "gone", GONE


class Zeros:
    """A real microphone hisses a little. One that sends nothing but zeros is muted, or none."""
    HARD = b"\0" * BYTES

    def __init__(self, mic: Mic, device: str):
        self.mic, self.device, self.since, self.at = mic, device, 0, 0

    def see(self, frame: bytes) -> None:
        if frame != self.HARD:
            self.since = 0
            if self.mic.trouble in ("muted", "silent", "retrying"):
                self.mic._tell("")
            return
        self.since += 1
        if self.since == int(SILENT * RATE / FRAME) and self.mic.trouble not in ("muted", "silent"):
            def ask():                  # this may take a moment, and the sound goes on
                ours = "terppilot" in self.device           # behind echo cancelling a quiet room can be nothing but zeros
                kind = ("muted", MUTED) if is_muted("" if ours else self.device) else ("", "") if ours else ("silent", QUIET)
                if kind[0] and self.since and self.mic.open:
                    self.mic._tell(*kind)
            threading.Thread(target=ask, daemon=True).start()


if __name__ == "__main__":
    print("through", tool() or "nothing")
    for d in devices():
        print("*" if d.default else " ", d.name, "|", d.title, file=sys.stdout)
