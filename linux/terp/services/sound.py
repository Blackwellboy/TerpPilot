"""How loud, and out of which box. PulseAudio and PipeWire through pactl, or PipeWire alone through wpctl and pw-dump."""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field

from ..core import Trouble, flat
from .commands import there, tool

MISSING = "I found no sound system that I can talk to. Install pulseaudio-utils (it has pactl), or wireplumber (it has wpctl)"
SILENT = "there is no sound device here"


@dataclass
class Box:
    """Something that plays or records."""
    id: str                             # what the program wants to hear
    name: str                           # what the system calls it
    label: str                          # what people call it
    volume: int | None = None
    muted: bool = False
    channels: list[int] = field(default_factory=list)
    props: dict = field(default_factory=dict)
    ports: list[tuple[str, str, bool]] = field(default_factory=list)       # name, label, whether something may be plugged in there
    port: str = ""


@dataclass
class Stream:
    """The sound of one app."""
    id: str
    app: str
    binary: str
    pid: int
    volume: int | None
    muted: bool
    quiet: bool                         # paused by the app
    box: str = ""
    channels: list[int] = field(default_factory=list)


class Pulse:
    """`pactl` in plain text: its JSON loses every name that is not plain English."""
    program = "pactl"

    def __init__(self):
        tool("pactl", "info", wait=3)

    def _blocks(self, what: str) -> list[dict]:
        out, now, part = [], None, ""
        for line in tool("pactl", "list", what).splitlines():
            if m := re.match(r"\S.* #(\d+)$", line):
                now, part = {"id": m[1], "props": {}, "ports": [], "profiles": []}, ""
                out.append(now)
            elif now is None:
                continue
            elif m := re.match(r"\t([^\t:][^:]*):\s*(.*)$", line):
                part = m[1]
                now[part] = m[2]
            elif part == "Properties" and (m := re.match(r'\t\t(\S+) = "(.*)"?$', line)):
                now["props"][m[1]] = m[2].removesuffix('"')
            elif part == "Ports" and (m := re.match(r"\t\t([^\t\s]+): (.*?) \((.*)\)$", line)):
                now["ports"].append((m[1], m[2], "not available" not in m[3]))
            elif part == "Ports" and now["ports"] and (m := re.match(r"\t+Part of profile\(s\): (.*)$", line)):
                now["profiles"].append((now["ports"][-1][0], [p.strip() for p in m[1].split(",")]))
        return out

    @staticmethod
    def _channels(b: dict) -> list[int]:
        return [int(x) for x in re.findall(r"(\d+) */ *\d+%", b.get("Volume", ""))]

    def boxes(self, mic: bool = False) -> list[Box]:
        out = []
        for b in self._blocks("sources" if mic else "sinks"):
            name, ch = b.get("Name", ""), self._channels(b)
            if name == "auto_null" or mic and (b.get("Monitor of Sink", "n/a") != "n/a" or b["props"].get("device.class") == "monitor"):
                continue
            out.append(Box(name, name, b.get("Description", "") or name, _percent(ch), b.get("Mute") == "yes", ch, b["props"], b["ports"], b.get("Active Port", "")))
        return out

    def standard(self, mic: bool = False) -> str:
        return tool("pactl", "get-default-source" if mic else "get-default-sink").strip()

    def louder(self, box: Box, to: int, mic: bool = False) -> None:
        tool("pactl", "set-source-volume" if mic else "set-sink-volume", box.id, *_spread(box.channels, to))

    def mute(self, box: Box, on: bool, mic: bool = False) -> None:
        tool("pactl", "set-source-mute" if mic else "set-sink-mute", box.id, str(int(on)))

    def choose(self, box: Box, port: str = "", mic: bool = False) -> None:
        kind = "source" if mic else "sink"
        if port and port != box.port:
            tool("pactl", f"set-{kind}-port", box.id, port)
        tool("pactl", f"set-default-{kind}", box.id)
        for s in self._blocks("source-outputs" if mic else "sink-inputs"):         # PulseAudio leaves what plays already where it is
            if s["props"].get("media.role") not in ("event", "filter") and "Peak detect" not in s["props"].get("media.name", ""):
                try:
                    tool("pactl", "move-source-output" if mic else "move-sink-input", s["id"], box.id)
                except Trouble:
                    pass

    def streams(self) -> list[Stream]:
        out = []
        for s in self._blocks("sink-inputs"):
            p, ch = s["props"], self._channels(s)
            pid = p.get("application.process.id", "")
            out.append(Stream(s["id"], p.get("application.name") or p.get("media.name") or p.get("node.name", ""), p.get("application.process.binary", ""), int(pid) if pid.isdigit() else 0, _percent(ch), s.get("Mute") == "yes", s.get("Corked") == "yes", s.get("Sink", ""), ch))
        return out

    def stream_louder(self, s: Stream, to: int) -> None:
        tool("pactl", "set-sink-input-volume", s.id, *_spread(s.channels, to))

    def stream_mute(self, s: Stream, on: bool) -> None:
        tool("pactl", "set-sink-input-mute", s.id, str(int(on)))

    def other_plugs(self, mic: bool = False) -> list[tuple[str, str, str]]:
        """What could be used after the sound card is switched over, such as a TV on HDMI: label, card, profile."""
        out = []
        for c in self._blocks("cards"):
            active = c.get("Active Profile", "")
            for (port, label, free), (_, profiles) in zip(c["ports"], c["profiles"]):
                fit = [p for p in profiles if ("input" in p if mic else "output" in p or p.startswith(("a2dp", "headset")))]
                if free and fit and active not in profiles and ("input" in port or "[In]" in port) == mic:
                    keeps = [p for p in fit if ("output" if mic else "input") in p]
                    out.append((label, c.get("Name", ""), (keeps or fit)[0]))
        return out

    def profile(self, card: str, name: str) -> None:
        tool("pactl", "set-card-profile", card, name)

    def active(self, card: str) -> str:
        return next((c.get("Active Profile", "") for c in self._blocks("cards") if c.get("Name") == card), "")


class Wire:
    """PipeWire without its PulseAudio side."""
    program = "wpctl"

    def __init__(self):
        if not there("pw-dump"):
            raise Trouble("pw-dump is missing. It is in the package pipewire-bin or pipewire-utils")
        self._dump()

    def _dump(self) -> list[dict]:
        try:
            return json.loads(tool("pw-dump", wait=4) or "[]")
        except ValueError:
            raise Trouble("PipeWire gave no clear answer") from None

    def _nodes(self, kind: str) -> list[tuple[str, dict, dict]]:
        out = []
        for o in self._dump():
            info = o.get("info") or {}
            props = info.get("props") or {}
            if props.get("media.class") == kind:
                values = next((p for p in (info.get("params") or {}).get("Props") or [] if "channelVolumes" in p), {})
                out.append((str(o["id"]), props, values))
        return out

    @staticmethod
    def _level(values: dict) -> int | None:
        ch = values.get("channelVolumes") or []
        return round(max(ch) ** (1 / 3) * 100) if ch else None

    def boxes(self, mic: bool = False) -> list[Box]:
        out = []
        for id, p, v in self._nodes("Audio/Source" if mic else "Audio/Sink"):
            if p.get("node.name") != "auto_null":
                level, muted = self._level(v), bool(v.get("mute"))
                if m := re.search(r"Volume: ([\d.]+)( \[MUTED\])?", self._try("get-volume", id)):       # a card may keep its volume elsewhere, and wpctl knows where
                    level, muted = round(float(m[1]) * 100), bool(m[2])
                out.append(Box(id, p.get("node.name", ""), p.get("node.description") or p.get("node.nick") or p.get("node.name", ""), level, muted, [], p))
        return out

    @staticmethod
    def _try(*args: str) -> str:
        try:
            return tool("wpctl", *args)
        except Trouble:
            return ""

    def standard(self, mic: bool = False) -> str:
        want = "default.audio.source" if mic else "default.audio.sink"
        for o in self._dump():
            for m in o.get("metadata") or []:
                if m.get("key") == want and isinstance(m.get("value"), dict):
                    return m["value"].get("name", "")
        return ""

    def louder(self, box: Box, to: int, mic: bool = False) -> None:
        tool("wpctl", "set-volume", box.id, f"{to}%")

    def mute(self, box: Box, on: bool, mic: bool = False) -> None:
        tool("wpctl", "set-mute", box.id, str(int(on)))

    def choose(self, box: Box, port: str = "", mic: bool = False) -> None:
        tool("wpctl", "set-default", box.id)

    def streams(self) -> list[Stream]:
        apps, out = {str(o["id"]): (o.get("info") or {}).get("props") or {} for o in self._dump() if o.get("type", "").endswith(":Client")}, []
        for id, p, v in self._nodes("Stream/Output/Audio"):
            p = {**apps.get(str(p.get("client.id")), {}), **p}
            pid = str(p.get("application.process.id") or p.get("pipewire.sec.pid") or "")
            out.append(Stream(id, p.get("application.name") or p.get("node.name", ""), p.get("application.process.binary", ""), int(pid) if pid.isdigit() else 0, self._level(v), bool(v.get("mute")), False))
        return out

    def stream_louder(self, s: Stream, to: int) -> None:
        tool("wpctl", "set-volume", s.id, f"{to}%")

    def stream_mute(self, s: Stream, on: bool) -> None:
        tool("wpctl", "set-mute", s.id, str(int(on)))

    def other_plugs(self, mic: bool = False) -> list:
        return []


def _percent(channels: list[int]) -> int | None:
    return round(max(channels) / 655.36) if channels else None


def _spread(channels: list[int], to: int) -> list[str]:
    """The same balance between left and right as before."""
    top = max(channels, default=0)
    if not top or min(channels) == top:
        return [f"{to}%"]
    return [str(round(to * 655.36 * c / top)) for c in channels]


# What people say, and what may stand in a device's name, its plug or its kind.
SAME = (("headphones", "headphone", "earphones", "headset", "earbuds", "earpods", "airpods", "buds", "cans"), ("speakers", "speaker", "loudspeaker", "built", "internal", "laptop"),
        ("tv", "television", "hdmi", "displayport", "monitor", "display", "screen"), ("bluetooth", "bluez", "a2dp", "wireless"), ("mic", "microphone"), ("webcam", "camera", "cam"))
EMPTY = {"the", "my", "a", "on", "to", "of", "out", "output", "input", "sound", "audio", "device", "through", "from", "and"}


def words(s: str) -> list[str]:
    return [w for w in re.findall(r"\w+", s.casefold().replace("_", " ")) if w not in EMPTY]


def fits(said: str, name: str, more: str = "") -> int:
    """How well a name fits what was said. 0: not at all. The very words count more than their relatives."""
    want, a, b = words(said), set(words(name)), set(words(name + " " + more))
    points = 0
    for w in want:
        if w in a or w.rstrip("s") in a or w + "s" in a:
            points += 4
        elif len(w) > 2 and any(w in x for x in a):
            points += 3
        elif w in b:
            points += 2
        elif any(w in group and any(g in b or len(g) > 3 and any(g in x for x in b) for g in group) for group in SAME):
            points += 1
        else:
            return 0
    return points


def for_app(said: str, items: list, identity) -> list:
    """Prefer the display name, then the program ID, then a complete short name.
    Device matching drops words like 'audio' and accepts substrings. Those can
    distinguish two apps, as in 'Ripple Audio' and 'Ripple Video'."""
    tokens = lambda s: re.findall(r"\w+|[+#]", s.casefold().replace("_", " "))
    want = tokens(said)
    if not want:
        return []

    def rank(item):
        label = tokens(item.app)
        if label == want:
            return 3
        # A generic ID such as org.example.music cannot make YouTube Music
        # a replacement for an absent Music. Keep "media player" for VLC.
        if label[-len(want):] == want:
            return int(want in (["media", "player"], ["video", "player"], ["music", "player"]))
        program = identity(item).casefold().removesuffix(".desktop")
        if want in (tokens(program), tokens(program.rsplit(".", 1)[-1])):
            return 2
        # Allow short forms for a generic descriptor, not a different edition.
        rest = " ".join(label[len(want):])
        return int(label[:len(want)] == want and rest in (
            "media player", "music player", "video player", "player", "music", "browser", "web browser"))

    rated = [(rank(item), item) for item in items]
    top = max((r for r, _ in rated), default=0)
    hits = [item for r, item in rated if r and r == top]
    programs = {identity(item).casefold().removesuffix(".desktop") for item in hits if identity(item)}
    if len(programs) > 1 or top < 3 and len({tuple(tokens(item.app)) for item in hits}) > 1:
        raise Trouble(f"More than one app matches {flat(said)[:40]}. Which one do you mean?")
    return hits


class Sound:
    """The questions that the acts ask. Everything is read back."""
    def __init__(self):
        self._back = None

    @property
    def back(self):
        if self._back is None:
            why = ""
            for kind in (Pulse, Wire):
                if there(kind.program):
                    try:
                        self._back = kind()
                        return self._back
                    except Trouble as e:
                        why = str(e)
            raise Trouble("the sound system of this PC does not answer. Is PipeWire or PulseAudio running?" if why else MISSING)
        return self._back

    def forget(self) -> None:
        """Another sound system may have come up."""
        self._back = None

    def box(self, mic: bool = False) -> Box:
        """The one that is used now."""
        try:
            all, name = self.back.boxes(mic), self.back.standard(mic)
        except Trouble:
            self.forget()
            all, name = self.back.boxes(mic), self.back.standard(mic)
        got = next((b for b in all if b.name == name), None) or (all[0] if all and (len(all) == 1 or not name) else None)
        if not got:
            raise Trouble("I found no microphone" if mic else SILENT)
        return got

    def _until(self, look, good, tries: int = 12):
        for i in range(tries):              # some devices take a moment
            if good(now := look()):
                return now
            time.sleep(.03)
        return None

    def volume(self, to: int, box: Box | None = None, mic: bool = False) -> int:
        box = box or self.box(mic)
        if box.volume is None:
            raise Trouble("this sound device has no volume of its own")
        to = max(0, to)                    # whoever asks keeps it to 100. Above that is only what was there before
        if to > 0 and box.muted:
            self.back.mute(box, False, mic)
        self.back.louder(box, to, mic)
        got = self._until(lambda: self.find(box.name, mic), lambda b: b and b.volume is not None and abs(b.volume - to) <= (7 if b.volume != box.volume else 1) and (not to or not b.muted))      # some devices have coarse steps
        if not got:
            raise Trouble("the volume did not change")
        return got.volume

    def mute(self, on: bool, box: Box | None = None, mic: bool = False) -> None:
        box = box or self.box(mic)
        self.back.mute(box, on, mic)
        if not self._until(lambda: self.find(box.name, mic), lambda b: b and b.muted == on):
            raise Trouble("this microphone cannot be muted" if mic else "this sound device cannot be muted")

    def again(self, box: Box, mic: bool = False) -> Box:
        """The same box as it is now, also when another one is in use by now. With its old balance, which is lost at 0."""
        got = self.find(box.name, mic)
        if not got:
            raise Trouble("the sound device that was changed is not there any more")
        if len(got.channels) == len(box.channels):
            got.channels = box.channels
        return got

    def find(self, name: str, mic: bool = False) -> Box | None:
        return next((b for b in self.back.boxes(mic) if b.name == name), None)

    def list(self, mic: bool = False) -> list[tuple[str, Box, str]]:
        """What can be chosen: label, box, plug. A laptop's headphones and speakers are two plugs of one box."""
        out = []
        for b in self.back.boxes(mic):
            open_ = [p for p in b.ports if p[2]]
            if len(open_) > 1:
                out += [(f"{label} ({b.label})", b, port) for port, label, _ in open_]
            else:
                out.append((b.label, b, open_[0][0] if open_ else ""))
        return out

    def choose(self, said: str, mic: bool = False) -> str:
        """Moves the sound there. Gives the name of the place."""
        what = "microphone" if mic else "sound output"
        def more(b: Box, port: str) -> str:
            label = next((p[1] for p in b.ports if p[0] == port), "")
            return " ".join((label, port.replace("-", " "), b.name.replace(".", " ").replace("-", " "), str(b.props.get("device.form_factor") or b.props.get("device.form-factor") or ""), str(b.props.get("device.bus") or "")))
        all = self.list(mic)
        def rate():
            rated = sorted(((fits(said, label, more(b, port)), i) for i, (label, b, port) in enumerate(all)), reverse=True)
            return [r for r in rated if r[0] and r[0] == rated[0][0]]
        best = rate()
        if not best:
            plugs = [(fits(said, label), label, card, profile) for label, card, profile in self.back.other_plugs(mic)]
            top = max((p[0] for p in plugs), default=0)
            if top:
                _, label, card, profile = next(p for p in plugs if p[0] == top)
                before = {b.name for b in self.back.boxes(mic)}
                self.back.profile(card, profile)
                new = self._until(lambda: [b for b in self.back.boxes(mic) if b.name not in before], bool, 40)
                if new:
                    all = [(label, new[0], new[0].port)]
                    best = [(1, 0)]
        if not best:
            names = [l for l, _, _ in all]
            raise Trouble(f"there is no {what} like that. " + ("There is " + listed(names) if names else "I found none at all"))
        if len(best) > 1:
            standard = self.back.standard(mic)
            here = [r for r in best if all[r[1]][1].name == standard and (not all[r[1]][2] or all[r[1]][2] == all[r[1]][1].port)]
            if len({all[i][0] for _, i in best}) > 1 and not here:
                raise Trouble("more than one fits: " + listed([all[i][0] for _, i in sorted(best, key=lambda r: r[1])]) + ". Say which one")
            best = here or best
        label, box, port = all[best[0][1]]
        self.back.choose(box, port, mic)
        if not self._until(lambda: (self.back.standard(mic), (self.find(box.name, mic) or box).port), lambda n: n[0] == box.name and (not port or n[1] in (port, "")), 30):
            raise Trouble(f"the {what} did not change")
        return label

    def streams(self, app: str = "") -> list[Stream]:
        """What makes a sound, without TerpPilot's own voice. `app`: only of that one."""
        me = os.getpid()
        mine = _children(me)            # an app that was started from here is not our voice
        all = [s for s in self.back.streams() if s.pid != me and "terppilot" not in s.app.lower() and not (s.pid in mine and s.binary in VOICES) and not (not s.pid and s.app in VOICES)]
        if not app:
            return all
        return for_app(app, all, lambda s: s.binary)


VOICES = ("paplay", "pacat", "pw-play", "pw-cat", "aplay", "espeak-ng", "espeak", "piper", "ffplay", "canberra-gtk-play")


def _children(pid: int) -> set[int]:
    try:
        with open(f"/proc/{pid}/task/{pid}/children") as f:
            return {int(x) for x in f.read().split()}
    except OSError:
        return set()


def listed(names: list[str]) -> str:
    names = [flat(n) for n in names]
    return " and ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)
