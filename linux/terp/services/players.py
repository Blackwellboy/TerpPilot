"""Music and videos of any app, through MPRIS. Which player is meant: the one that was named, the one that plays, the one in front, the last one."""
from __future__ import annotations

import re
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from ..core import Trouble, Unsure, cut, flat
from .bus import Bus, Refused
from .sound import for_app, listed

HEAD, PATH = "org.mpris.MediaPlayer2.", "/org/mpris/MediaPlayer2"
PLAYER = "org.mpris.MediaPlayer2.Player"


@dataclass
class Player:
    bus: str
    app: str
    entry: str
    state: str                          # Playing, Paused, Stopped
    title: str
    artist: str
    track: str
    can: dict
    pid: int = 0
    owner: str = ""

    @property
    def what(self) -> str:
        return cut(flat(self.title + (" by " + self.artist if self.artist else "")), 120)


class Players:
    def __init__(self, bus: Bus):
        self.bus, self.last, self._dead = bus, "", {}

    def _owner(self, name: str) -> str:
        return self.bus.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus.GetNameOwner", "s", (name,), wait=.4)

    def _one(self, name: str) -> Player | None:
        if self._dead.get(name, 0) > time.monotonic():
            return None
        try:
            owner = self._owner(name)
            p = self.bus.all(owner, PATH, PLAYER, wait=.6, start=False)
        except Refused as e:
            if e.name.endswith(("NoReply", "Timeout")):         # it hangs. It is not asked again for a while, so that it holds up nobody
                self._dead[name] = time.monotonic() + 20
            return None
        try:
            root = self.bus.all(owner, PATH, HEAD[:-1], wait=.4, start=False)
        except Refused:
            root = {}
        m = p.get("Metadata") or {}
        by = m.get("xesam:artist") or []
        entry = str(root.get("DesktopEntry") or "")
        app = str(root.get("Identity") or "") or re.sub(r"\.instance.*", "", name[len(HEAD):]).capitalize()
        return Player(name, app, entry, str(p.get("PlaybackStatus") or "Stopped"), str(m.get("xesam:title") or ""), ", ".join(map(str, by)) if isinstance(by, (list, tuple)) else str(by), str(m.get("mpris:trackid") or ""),
                      {k: p.get(k) for k in ("CanPlay", "CanPause", "CanGoNext", "CanGoPrevious", "CanControl")}, self.bus.pid(owner), owner)

    def all(self) -> list[Player]:
        """In the order in which they were last used, as far as that is known."""
        try:
            names = [n for n in self.bus.names() if n.startswith(HEAD)]
        except Refused as e:
            raise Trouble("I can't reach the media players: " + str(e)) from None
        order = [self.last] if self.last else []
        if HEAD + "playerctld" in names:                                        # it stands in for another one, and knows who was last
            names.remove(HEAD + "playerctld")
            try:
                order += self.bus.get(HEAD + "playerctld", PATH, "com.github.altdesktop.playerctld.PlayerNames", wait=.4)
            except Refused:
                pass
        # Plasma's browser add-on shows the same film as the browser itself.
        names.sort(key=lambda n: (order.index(n) if n in order else 99, n))
        if not names:
            return []
        with ThreadPoolExecutor(min(8, len(names))) as pool:
            return [p for p in pool.map(self._one, names) if p]

    def choose(self, act: str, app: str = "", screen=None) -> list[Player]:
        """Who is meant. Several only for "pause"."""
        all = self.all()
        if app:
            all = for_app(app, all, lambda p: p.entry)
            if not all:
                raise Trouble(f"{cut(flat(app), 40)} has no player that is open")
        playing = [p for p in all if p.state == "Playing"]
        if act == "pause":
            return playing
        front = [p for p in all if screen is not None and (p.pid and p.pid == getattr(screen, "pid", 0) or p.entry and p.entry.lower().removesuffix(".desktop") == (getattr(screen, "bundle", "") or "").lower().removesuffix(".desktop"))]
        if act == "play":
            # Paused in the window in front of the user is what they look at. Otherwise what plays, plays.
            for some in ([p for p in front if p.state == "Paused"], playing, [p for p in all if p.state == "Paused"], front, [p for p in all if p.can.get("CanPlay") is not False]):
                if some:
                    return some[:1]
            return []
        return (([p for p in playing if p in front] or playing) or [p for p in all if p.state == "Paused"] or front or all)[:1]

    def _tell(self, p: Player, what: str) -> None:
        try:
            # A well-known MPRIS name can be reassigned after selection.
            if not p.owner or self._owner(p.bus) != p.owner:
                raise Trouble(f"{p.app} changed before I could control it")
            self.bus.call(p.owner, PATH, f"{PLAYER}.{what}", wait=2, start=False)
        except Refused as e:
            raise Trouble(f"{p.app} did not take that: {e}") from None
        self.last = p.bus

    def _until(self, p: Player, good, seconds: float = 1.5) -> Player | None:
        end = time.monotonic() + seconds
        while True:
            now = self._one(p.bus)
            if not now or now.owner != p.owner:
                raise Unsure(f"{p.app} is no longer the same player")
            if good(now):
                return now
            if time.monotonic() > end:
                return None
            time.sleep(.03)

    def do(self, act: str, app: str = "", screen=None) -> tuple[str, list[Player]]:
        """What to say, and the players that were changed."""
        some = self.choose(act, app, screen)
        if act == "pause":
            if not some:
                return "Nothing is playing.", []
            done, bad = [], []
            for p in some:
                try:
                    if p.can.get("CanPause") is False:
                        self._tell(p, "Stop")       # a live stream
                    else:
                        self._tell(p, "Pause")
                    (done if self._until(p, lambda n: n.state != "Playing") else bad).append(p)
                except Trouble:
                    bad.append(p)
            if bad:
                raise Trouble(listed([p.app for p in bad]) + " did not pause")
            return "", done
        if not some:
            raise Trouble("no player is open. Open one first")
        p = some[0]
        if act == "play":
            if p.state == "Playing":
                return f"{p.app} is playing already.", []
            self._tell(p, "Play")
            if not self._until(p, lambda n: n.state == "Playing", 3):
                raise Trouble(f"{p.app} did not start to play. Choose something in it first")
            return "", [p]
        if p.can.get("CanGoNext" if act == "next" else "CanGoPrevious") is False:
            raise Trouble(f"{p.app} has nothing {'after' if act == 'next' else 'before'} this")
        at = self._position(p)
        self._tell(p, "Next" if act == "next" else "Previous")
        # "previous" often only goes back to the beginning of the same title.
        if not self._until(p, lambda n: (n.track, n.title) != (p.track, p.title) or at > 1.5e6 and self._position(p) < at - 1e6, 2.5):
            if act == "previous" and at <= 3e6:
                return "", [p]
            raise Unsure(f"{p.app} got it, but I can't see that something else is playing")
        return "", [p]

    def _position(self, p: Player) -> int:
        try:
            return int(self.bus.get(p.owner, PATH, PLAYER + ".Position", wait=.4, start=False))
        except (Refused, TypeError, ValueError):
            return 0

    def now(self) -> str:
        """For "what is playing?"."""
        all = self.all()
        some = [p for p in all if p.state == "Playing"] or [p for p in all if p.state == "Paused"][:1]
        return ". ".join((p.what or "Something without a title") + f" in {p.app}" + ("" if p.state == "Playing" else ", paused") for p in some)
