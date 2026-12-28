"""Timers, alarms and reminders, once or again and again. They are on the disk, so they outlast a restart, and ring by a notification and a sound.

A countdown goes by the clock that nobody can set and that also runs while the PC sleeps. An alarm goes by the clock on the wall, wherever the PC is by then: 07:00 stays 07:00 after a
flight or in summer time. While TerpPilot is closed, systemd's timer of the user's own session rings the next one. It is made with systemd-run and lasts until the PC is turned off. So, as long as a timer is set, there is
also a small service in ~/.config/systemd/user, terppilot-bell-*.service, that makes it again at the next sign-in. It goes with the last timer. Where there is no systemd session, timers ring only while TerpPilot runs, and the user is told so.

    python -m terp.services.timers ring     what systemd starts: rings what is due, and arms the next one
    python -m terp.services.timers arm      at sign-in: rings what was missed, and arms the next one
    python -m terp.services.timers try      a notification with a sound in ten seconds, by systemd alone
"""
from __future__ import annotations

import fcntl
import html
import math
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
import wave
import zlib
from array import array
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone, tzinfo
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

from .. import when
from ..core import Step, Trouble, cut, flat, folder, quote
from .store import Store

MOST, FAR, SNOOZE = 100, 366 * 86400, 10        # timers at once, seconds ahead, minutes
LATE = 90                                       # seconds from which on it says when it was due
SAYING = 15                                     # seconds: so long it may take to say "stop the alarm" and to understand it
STALE = 600                                     # from here on it comes without the sound: nobody wants the alarm of this morning at noon
DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
MONTHS = "January February March April May June July August September October November December".split()        # not the PC's own: the sentence around them is in English
ANY = {"", "timer", "alarm", "reminder", "it", "that", "this", "true", "1", "one", "last", "countdown"}
EACH = {"all": "", "everything": "", "timers": "", "alarms": "alarm", "reminders": "reminder", "all timers": "", "all alarms": "alarm", "all reminders": "reminder"}        # "timers" are all of them
UNITS = {"min": "minute", "mins": "minute", "minutes": "minute", "hours": "hour", "hr": "hour", "hrs": "hour", "days": "day", "weeks": "week", "months": "month", "years": "year"}


class Clock:
    """Everything that is asked about the time. Tests bring their own."""

    def now(self) -> float:
        return time.time()

    def up(self) -> float:
        """Seconds since the start of the PC, with the time it slept. Nobody can set it."""
        return time.clock_gettime(time.CLOCK_BOOTTIME)

    def boot(self) -> str:
        try:
            return Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        except OSError:
            return ""

    _zone: tuple[Any, tzinfo] | None = None

    def zone(self) -> tzinfo:
        """The PC's zone as it is now. Python itself would keep the one from its own start."""
        name = os.environ.get("TZ", "").lstrip(":")
        try:
            if name and not name.startswith("/"):
                return ZoneInfo(name)
            at = Path(name or "/etc/localtime")
            s = at.stat()
            mark = (os.path.realpath(at), s.st_mtime_ns, s.st_ino)
            if not self._zone or self._zone[0] != mark:
                with at.open("rb") as f:
                    self._zone = mark, ZoneInfo.from_file(f, key=mark[0])
            return self._zone[1]
        except (OSError, ValueError, KeyError):
            return datetime.now().astimezone().tzinfo or timezone.utc

    def wait(self, on: threading.Event, seconds: float) -> None:
        on.wait(seconds)


# ---- times as people say them ----

def lasting(seconds: float) -> str:
    """90 is "1 minute 30 seconds"."""
    s = max(1, round(seconds))
    if s >= 3600:
        s = round(s / 60) * 60
    days = s // 86400 if s >= 172800 else 0
    s -= days * 86400
    parts = [(days, "day"), (s // 3600, "hour"), (0 if days else s % 3600 // 60, "minute"), (0 if days else s % 60, "second")]
    return " ".join(f"{n} {w}{'s' * (n != 1)}" for n, w in parts if n) or "1 second"


def clock_time(text: Any) -> tuple[int, int, int]:
    """"07:00", "7 pm", "7.30am", "noon"."""
    t = str(text).strip().lower().replace(".m.", "m").replace(" o'clock", "")
    t = {"noon": "12:00", "midday": "12:00", "midnight": "00:00"}.get(t, t)
    m = re.fullmatch(r"(\d{1,2})(?:[:.h](\d{2})(?::(\d{2}))?)?\s*(am|pm|a|p)?", t)
    h, mi, s = (int(m[1]), int(m[2] or 0), int(m[3] or 0)) if m else (99, 0, 0)
    if m and m[4]:
        h = h % 12 + 12 * m[4].startswith("p") if 1 <= h <= 12 else 99
    elif m and not m[2]:
        h = 99                                  # "7" may be morning or evening
    if h == 24 and not mi:
        h = 0
    if h > 23 or mi > 59 or s > 59:
        raise Trouble(f"{quote(cut(str(text), 40))} is no clock time I know. Write it like 07:00 or 7 pm")
    return h, mi, s


def day_of(text: Any, today: datetime) -> datetime:
    """"tomorrow", "monday", "2027-01-05"."""
    t, start = str(text).strip().lower(), today.replace(hour=0, minute=0, second=0, microsecond=0)
    if t in ("today", "tonight"):
        return start
    if t == "tomorrow":
        return start + timedelta(days=1)
    if (d := weekday(t.removeprefix("on ").removeprefix("next "))) is not None:
        return start + timedelta(days=(d - start.weekday()) % 7 or 7 * ("next " in t))         # said on a Friday, "next Friday" is not today
    try:
        return datetime.strptime(t, "%Y-%m-%d")
    except ValueError:
        raise Trouble(f"{quote(cut(str(text), 40))} is no day I know. Write it like 2027-01-05, tomorrow or monday") from None


def weekday(t: str) -> int | None:
    t = t.strip().lower()
    hits = [i for i, d in enumerate(DAYS) if t in (d, d + "s") or len(t) >= 3 and d.startswith(t)]
    return hits[0] if len(hits) == 1 else None


def how_often(step: dict) -> dict | None:
    """What "every" and "days" mean: {"unit", "n"} or {"days": [0, 1]}. Nothing: only once."""
    if step.get("days"):
        days = step["days"] if isinstance(step["days"], (list, tuple)) else [step["days"]]
        got = {d if isinstance(d, int) and not isinstance(d, bool) and 0 <= d < 7 else weekday(str(d)) for d in days}
        if None in got:
            raise Trouble("I don't know one of these days")
        return dict(days=sorted(got))
    e = step.get("every")
    if e in (None, "", False):
        return None
    t = re.sub(r"\b(?:every|each|the|and|on)\b|[,;&]", " ", str(e).lower())
    t = " ".join(t.split())
    named = dict(daily="day", weekly="week", monthly="month", yearly="year", annually="year", hourly="hour")
    t = named.get(t, t)
    if t in ("weekday", "weekdays", "workday", "workdays"):
        return dict(days=[0, 1, 2, 3, 4])
    if t in ("weekend", "weekends"):
        return dict(days=[5, 6])
    if t and all(weekday(w) is not None for w in t.split()):
        return dict(days=sorted({weekday(w) for w in t.split()}))
    m = re.fullmatch(r"(\d+(?:\.\d+)?|other)?\s*([a-z]*)", t)
    unit = UNITS.get(m[2], m[2] or "minute") if m else ""
    if unit not in ("minute", "hour", "day", "week", "month", "year"):
        raise Trouble(f"I don't know how often {quote(cut(str(e), 40))} is. Write it like day, weekday, monday, 2 weeks or 30 minutes")
    n = 2.0 if m[1] == "other" else float(m[1] or 1)
    if unit == "hour":
        unit, n = "minute", n * 60
    if n != int(n) or not 1 <= n <= (525600 if unit == "minute" else 366):
        raise Trouble("that is too often or too seldom. Every minute is the most I do")
    return dict(unit=unit, n=int(n))


def often(e: dict | None) -> str:
    if not e:
        return ""
    if days := e.get("days"):
        return "every day" if len(days) == 7 else "every weekday" if days == [0, 1, 2, 3, 4] else "every weekend" if days == [5, 6] else "every " + " and ".join(DAYS[d].capitalize() for d in days)
    unit, n = ("hour", e["n"] // 60) if e["unit"] == "minute" and e["n"] % 60 == 0 else (e["unit"], e["n"])
    return f"every {unit}" if n == 1 else f"every {n} {unit}s"


def after(wall: datetime, e: dict, now: datetime) -> datetime:
    """The first time after `now` (and after `wall`) that it comes round, on the clock on the wall."""
    now = max(now, wall)
    if days := e.get("days"):
        d = wall.replace(year=now.year, month=now.month, day=now.day)
        while d <= now or d.weekday() not in days:
            d += timedelta(days=1)
        return d
    if e["unit"] in ("day", "week"):
        step = timedelta(days=e["n"] * (7 if e["unit"] == "week" else 1))
        return wall + step * ((now - wall) // step + 1)
    months, k = e["n"] * (12 if e["unit"] == "year" else 1), 1
    while True:
        y, m = divmod(wall.year * 12 + wall.month - 1 + months * k, 12)
        day = e.get("day", wall.day)            # the 31st stays the 31st after a February
        last = (datetime(y + (m == 11), (m + 1) % 12 + 1, 1) - timedelta(days=1)).day
        d = wall.replace(year=y, month=m + 1, day=min(day, last))
        if d > now:
            return d
        k += 1


def named(text: Any) -> str:
    """How a timer is called, for comparing: "to call Mom!" is "call mom"."""
    w = " ".join(re.sub(r"[^\w' ]+", " ", str(text).casefold()).split())
    return re.sub(r"^(?:(?:the|my|a|an|to|for) )+", "", w)


@dataclass
class Rung:
    """One that is due now."""
    timer: dict
    late: float
    words: str                      # to show and to say

    @property
    def quiet(self) -> bool:
        return self.late > STALE


# ---- the timers ----

class Timers:
    def __init__(self, store: Store | None = None, clock: Clock | None = None, later: "Later | None" = None, bell: "Bell | None" = None, keep: Callable = lambda back: None):
        self.store, self.clock = store or Store(), clock or Clock()
        self.later = later if later is not None else Later(self.store.at)
        self.bell, self.keep, self.changed = bell, keep, lambda: None
        self._stamp: Any = ()
        self._kept: dict = {"timers": [], "rung": []}
        self._done: set[tuple] = set()          # rung, but the disk did not take it
        self._told = False
        self._look, self._over, self._owner = threading.Event(), threading.Event(), None
        self._arming = threading.Lock()
        self._arms: list[threading.Thread] = []
        self._lock = threading.RLock()

    # ---- what there is ----

    def _data(self) -> dict:
        with self._lock:
            stamp = self.store.stamp("timers")
            if stamp != self._stamp:
                self._kept, self._stamp = self._clean(self.store.load("timers", {"timers": [], "rung": []})), stamp
            return self._kept

    @staticmethod
    def _clean(d: dict) -> dict:
        """Only whole entries. One broken by hand does not cost the others."""
        def good(t: Any) -> bool:
            if not (isinstance(t, dict) and isinstance(t.get("id"), str) and isinstance(t.get("what"), str) and isinstance(t.get("at"), (int, float)) and math.isfinite(t["at"])):
                return False
            try:
                if t.get("wall"):
                    datetime.fromisoformat(t["wall"])
                e = t.get("every")
                return not e or bool(e.get("days")) and set(e["days"]) <= set(range(7)) and bool(t.get("wall")) or e.get("unit") in ("minute", "day", "week", "month", "year") and int(e["n"]) >= 1 and (e["unit"] == "minute" or bool(t.get("wall")))
            except (ValueError, TypeError, KeyError, AttributeError):
                return False
        return {**d, "timers": [t for t in d["timers"] if good(t)] if isinstance(d.get("timers"), list) else [], "rung": [t for t in d["rung"] if good(t)] if isinstance(d.get("rung"), list) else []}

    def _change(self, do: Callable[[dict], None]) -> None:
        def go(d: dict) -> dict:
            d = self._clean(d)
            do(d)
            d["timers"].sort(key=self.when)
            return d
        self.store.change("timers", {"timers": [], "rung": []}, go)
        self._stamp = ()
        self._look.set()
        self.arm()
        self.changed()

    def _moment(self, wall: datetime, second: bool = False) -> float:
        """In autumn one hour comes twice. `second`: the later one is meant."""
        return wall.replace(tzinfo=self.clock.zone(), fold=int(second)).timestamp()

    def when(self, t: dict) -> float:
        """The moment it rings, by the PC's clock as it is set now."""
        if t.get("wall"):
            return self._moment(datetime.fromisoformat(t["wall"]), t.get("fold") == 1)
        if t.get("boot") and t["boot"] == self.clock.boot():
            return self.clock.now() + t["up"] - self.clock.up()
        return float(t["at"])

    def all(self) -> list[dict]:
        """The next one first. "at" is right by the clock as it is now, and "for" is what it is for, as in a step."""
        return sorted(({**t, "at": self.when(t), "for": t["what"]} for t in self._data()["timers"] if (t["id"], t["at"]) not in self._done), key=lambda t: t["at"])

    def local(self, at: float) -> datetime:
        return datetime.fromtimestamp(at, self.clock.zone()).replace(tzinfo=None)

    def says(self, at: float) -> str:
        """"07:00 tomorrow"."""
        d, n = self.local(at), self.local(self.clock.now())
        off = (d.date() - n.date()).days
        day = {0: "", 1: " tomorrow", -1: " yesterday"}.get(off, " on " + DAYS[d.weekday()].capitalize() if 0 < off < 7 else f" on {d.day} {MONTHS[d.month - 1]}" + (f" {d.year}" if d.year != n.year else ""))
        return d.strftime("%H:%M") + day

    def facts(self) -> str:
        """For the brain. The names in it are data."""
        out = [f"{t['kind']} {quote(cut(t['what'], 80)) if t['what'] else 'without a name'} " + (f"at {self.says(t['at'])}" + (f", {often(t['every'])}" if t.get("every") else "") if t.get("wall") else f"in {lasting(t['at'] - self.clock.now())}" + (f", {often(t['every'])}" if t.get("every") else ""))
               for t in self.all()[:20]]
        return "Timers: " + "; ".join(out) if out else ""

    def told(self) -> str:
        """For "how long is left?"."""
        all_ = self.all()
        if not all_:
            return "There is no timer."
        def one(t: dict) -> str:
            name = f"“{t['what']}”" if t["what"] else f"Your {t['kind']}"
            return (f"{name} rings {often(t['every'])}, next at {self.says(t['at'])}" if t.get("every") else f"{name} rings at {self.says(t['at'])}" if t.get("wall") else f"{name} has {lasting(t['at'] - self.clock.now())} left") + "."
        return " ".join(one(t) for t in all_[:5]) + (f" And {len(all_) - 5} more." if len(all_) > 5 else "")

    # ---- setting and dropping ----

    def serve(self, step: dict) -> str:
        if step.get("list"):
            return self.told()
        if step.get("snooze") not in (None, False, ""):
            return self.snooze(step["snooze"])
        if step.get("cancel") not in (None, False, "") and not step.get("correcting"):
            return self.cancel(step["cancel"])
        return self.set(step)

    def set(self, step: dict) -> str:
        what = cut(flat(str(step.get("for") or "")), 80)
        e, now = how_often(step), self.clock.now()
        kind = "alarm" if step.get("alarm") is True or str(step.get("alarm")).lower() == "true" else "timer"
        t: dict = dict(id=uuid.uuid4().hex[:12], what=what, kind=kind, made=now)
        if step.get("at") not in (None, ""):
            t.update(self._wall(step, e))
            if kind == "timer":
                t["kind"] = "reminder"
            if e and e.get("unit") == "minute":
                raise Trouble("for something every few minutes, leave out the clock time")
        else:
            if step.get("on") not in (None, ""):
                raise Trouble("a reminder on a day needs a clock time")
            s = self._seconds(step, e)
            t.update(at=now + s)
            if e and e.get("unit") != "minute":         # "in an hour, and then every day"
                wall = self.local(now + s).replace(microsecond=0)
                t.update(wall=wall.isoformat(), fold=int(self._moment(wall) < now + s - 1))
            else:
                t.update(boot=self.clock.boot(), up=self.clock.up() + s)
        if e:
            if e.get("unit") in ("month", "year"):
                e["day"] = datetime.fromisoformat(t["wall"]).day
            t["every"] = e

        old = None
        def add(d: dict) -> None:
            nonlocal old
            if step.get("correcting"):
                # Check again under the store lock, after confirmation. An expired
                # timer cannot be replaced by another one with the same name.
                previous = step.get("cancel") and getattr(step, "timer_receipt", None)
                old = next((x for x in d["timers"] if (x["id"], x["at"]) == previous), None)
                if not old or self.when(old) <= self.clock.now():
                    raise Trouble("I couldn't find the original timer. Please say which one to change")
                d["timers"].remove(old)
            if len(d["timers"]) >= MOST:
                raise Trouble(f"there are {MOST} timers already. Cancel some first")
            d["timers"].append(t)
        self._change(add)
        if isinstance(step, Step):
            step.timer_receipt = t["id"], t["at"]     # local to this call, never part of the saved step
        def undo(d: dict) -> None:
            d["timers"] = [x for x in d["timers"] if x["id"] != t["id"]]
            if old and not any(x["id"] == old["id"] for x in d["timers"]):
                d["timers"].append(old)
        self.keep(lambda: self._change(undo))
        said = ""
        if t.get("wall") and "seconds" not in step and "days" not in step:          # whoever worked the seconds out knows the day
            said = f"Set for {self.says(self.when(t))}" + (f", {often(e)}." if e else ".")
        warn = self._warn()
        return " ".join(x for x in (said or warn and f"The {t['kind']} is set.", warn) if x)

    def _warn(self) -> str:
        """Once: it does not ring while the program is closed."""
        if self._told or self.later.works():
            return ""
        self._told = True
        return "It rings only while TerpPilot is running, because this PC has no systemd user session."

    @staticmethod
    def _number(v: Any) -> float | None:
        try:
            n = float(v) if not isinstance(v, bool) else math.nan
        except (TypeError, ValueError):
            return None
        return n if math.isfinite(n) else None

    def _seconds(self, step: dict, e: dict | None) -> float:
        s, m = self._number(step.get("seconds")), self._number(step.get("minutes"))
        s = s if s is not None else m * 60 if m is not None else None
        if s is None and e and e.get("unit") == "minute":
            s = e["n"] * 60
        if s is None and e:
            raise Trouble("say at what time it should ring")
        if s is None or s <= 0:
            raise Trouble("a timer needs a number of minutes, or a clock time")
        if s > FAR:
            raise Trouble("that is more than a year away")
        return s

    def _wall(self, step: dict, e: dict | None) -> dict:
        now = self.local(self.clock.now())
        text, on = str(step["at"]).strip(), step.get("on")
        if m := re.fullmatch(r"(\d{4}-\d\d-\d\d)[T ](\d\d:\d\d(?::\d\d)?)(?:\.\d+)?", text):
            on, text = m[1], m[2]
        h, mi, s = clock_time(text)
        day = day_of(on, now) if on not in (None, "") else now
        wall = day.replace(hour=h, minute=mi, second=s, microsecond=0)
        if e and e.get("days"):
            if wall <= now or wall.weekday() not in e["days"]:
                wall = after(wall, e, max(now, wall))
        elif wall <= now:
            if on in (None, ""):
                wall += timedelta(days=1)
            elif weekday(str(on).lower().removeprefix("on ").removeprefix("next ")) is not None:
                wall += timedelta(days=7)
            elif e:
                wall = after(wall, e, now)
            else:
                raise Trouble("that time is over already")
        at, fold = self._moment(wall), 0
        if at <= self.clock.now():              # it was that late already, but the clock was set back since
            at, fold = self._moment(wall, True), 1
        if at - self.clock.now() > FAR + 86400:
            raise Trouble("that is more than a year away")
        return dict(wall=wall.isoformat(), at=at, fold=fold)

    def cancel(self, which: Any) -> str:
        all_, want = self.all(), "" if which is True else named(which)
        want = re.sub(r"^(1|one)(?= (?:timer|alarm|reminder)$)", r"\1 o'clock", want)                # "the alarm for one" is no "that one"
        # Keep an explicit kind for names and partial names as well as times.
        # A reminder called "morning" must not win over the morning alarm.
        kind = re.search(r"^(?:timer|alarm|reminder)(?= at )|(?<= )(?:timer|alarm|reminder)$", want)
        if kind:
            want = (want[:kind.start()] + want[kind.end():]).strip()
            if want in ("last", "that", "this", "it"):
                want = kind[0]   # report a lone other kind, but never hush it
            else:
                all_ = [t for t in all_ if self._is(t, kind[0])]
        if quiet := self._silence(want, all_, kind[0] if kind else ""):
            return quiet
        if want in EACH:
            hits = [t for t in all_ if not EACH[want] or self._is(t, EACH[want])]
            if not hits:
                raise Trouble("there is no timer")
        else:
            if want in ANY:
                same = [t for t in all_ if self._is(t, want)]
                if not same and len(all_) == 1 and ("alarm" in (want, all_[0]["kind"]) and want in ("timer", "alarm", "reminder") or want == "timer" and all_[0]["what"]):
                    raise Trouble(f"there is no {want}, only the {all_[0]['kind']} " + (quote(all_[0]["what"]) if all_[0]["what"] else f"at {self.says(all_[0]['at'])}"))
                hits = same if len(same) == 1 else all_ if len(all_) == 1 else []
                if not hits and len(all_) > 1:
                    raise Trouble("there are several: " + ", ".join(self._name(t) for t in all_[:6]) + ". Say which one")
            else:                                      # "pasta" for "the pasta water"
                hits = self._called(want, all_)
            if len(hits) > 1 and {t["what"] for t in hits} != {hits[0]["what"] or None}:
                raise Trouble("there are several: " + ", ".join(self._name(t) for t in hits[:6]) + ". Say which one")
            if len(hits) > 1:
                raise Trouble(f"there are {len(hits)} timers called {quote(cut(str(which), 40))}")
            if not hits:
                raise Trouble(f"there is no timer called {quote(cut(str(which), 40))}" if want not in ANY else "there is no timer")
        ids = {t["id"] for t in hits}
        old = [t for t in self._data()["timers"] if t["id"] in ids]
        self._change(lambda d: d.update(timers=[t for t in d["timers"] if t["id"] not in ids]))
        self.keep(lambda: self._change(lambda d: d["timers"].extend(t for t in old if t["id"] not in {x["id"] for x in d["timers"]})))
        return ""

    def _silence(self, want: str, all_: list[dict], kind: str) -> str:
        """ "Stop the alarm" while it rings is about the sound the user hears: not about the one for tomorrow, nor another one that is still to come. Nothing if no such one rings."""
        rings, left = self.bell.rings() if self.bell else [], []
        of = lambda those, kind: [t for t in those if not kind or self._is(t, kind)]
        rings = of(rings, kind)
        if want in EACH:                        # here those that are still to come go as well
            rings, left = of(rings, EACH[want]), of(all_, EACH[want])
        elif want in ("timer", "alarm", "reminder"):
            rings = of(rings, want) or (rings if len(rings) == 1 and not of(all_, want) else [])
        elif want not in ANY:
            rings = [t for t in self._called(want, rings + all_) if t in rings]
        if rings:
            self.bell.hush(rings)
        if left or not rings:
            return ""
        again = next((t for t in all_ if t.get("every") and t["id"] in {x["id"] for x in rings}), None)
        return "It is quiet." + (f" It rings again at {self.says(again['at'])}." if again else "")

    def _called(self, want: str, those: list[dict]) -> list[dict]:
        """By its name, by its time, or by a part of its name."""
        return [t for t in those if t["what"] and named(t["what"]) == want] or self._timed(want, those) or [t for t in those if set(want.split()) <= set(named(t["what"]).split())]

    @staticmethod
    def _is(t: dict, kind: str) -> bool:
        """ "Remind me in ten minutes to call Ada" is kept as a timer, and the user calls it a reminder."""
        return t["kind"] == kind or kind == "reminder" and t["kind"] == "timer" and str(t["what"] or "").lower().startswith("to ")

    def _name(self, t: dict) -> str:
        return quote(t["what"]) if t["what"] else f"one that rings at {self.says(t['at'])}" if t.get("wall") else f"one with {lasting(t['at'] - self.clock.now())} left"

    def _timed(self, want: str, all_: list[dict]) -> list[dict]:
        """ "My 7 am alarm", "the morning alarm", "the ten minute timer": by when it rings, or by how long it was set for."""
        if want in when.PARTS:
            return [t for t in all_ if self.local(t["at"]).hour in when.PARTS[want]]
        want = re.sub(r"\b([ap]) m\b", r"\1m", re.sub(r"(?<=\d)(am|pm)\b", r" \1", want))
        if long := when.seconds(want):
            return [t for t in all_ if not t.get("wall") and round(t["every"]["n"] * 60 if t.get("every") else t["at"] - t["made"]) == round(long)]
        if not (m := when.TIME.fullmatch(want)) or not (got := when.of_time(m)):
            return []
        h, mi, part, sure = got
        hours = {h} if sure else {h % 12 + 12 * (part not in ("am", "in the morning", "this morning"))} if part else {h % 12, h % 12 + 12}
        return [t for t in all_ if (d := self.local(t["at"])).minute == mi and d.hour in hours]

    def remove(self, id: str) -> None:
        self._change(lambda d: d.update(timers=[t for t in d["timers"] if t["id"] != id]))

    def snooze(self, minutes: Any = SNOOZE, id: str | None = None) -> str:
        """The one that rang last comes again."""
        n = SNOOZE if minutes is True or str(minutes).lower() == "true" else self._number(minutes)
        if n is None or not 0 < n <= 1440:
            raise Trouble("say for how many minutes")
        now = self.clock.now()
        last = next((r for r in reversed(self._data()["rung"]) if (r["id"] == id if id else abs(now - r["rang"]) < 3600)), None)
        if not last:
            raise Trouble("nothing rang just now")
        t = dict(id=uuid.uuid4().hex[:12], what=last["what"], kind=last["kind"], made=now, at=now + n * 60, boot=self.clock.boot(), up=self.clock.up() + n * 60)
        self._change(lambda d: (d["timers"].append(t), d.update(rung=[r for r in d["rung"] if r["id"] != last["id"]])))
        if self.bell:
            self.bell.hush([last])
        self.keep(lambda: self.remove(t["id"]))
        return ""

    # ---- ringing ----

    def due(self) -> list[Rung]:
        """Those that are due now. Whoever gets one here has to ring it: nobody else does. One that comes back moves on to its next time, and rings once however often it was missed."""
        now = self.clock.now()
        if not any(self.when(t) <= now + .02 for t in self._data()["timers"] if (t["id"], t["at"]) not in self._done):
            return []
        got: list[Rung] = []

        def take(d: dict) -> dict:
            d, left = self._clean(d), []
            for t in d["timers"]:
                at = self.when(t)
                if at > now + .02 or (t["id"], t["at"]) in self._done:
                    left.append(t)
                    continue
                got.append(Rung(t, max(0, now - at), self._words(t, at, now)))
                d["rung"] = (d["rung"] + [{**t, "rang": now}])[-5:]
                if e := t.get("every"):
                    left.append(self._next(t, e, now))
            d["timers"] = sorted(left, key=self.when)
            return d
        try:
            self.store.change("timers", {"timers": [], "rung": []}, take)
        except Trouble:                         # a full disk is no reason to be silent, nor to ring for ever
            if not got:
                return []
            self._done |= {(r.timer["id"], r.timer["at"]) for r in got}
        self._stamp = ()
        self.arm()
        self.changed()
        return got

    def _next(self, t: dict, e: dict, now: float) -> dict:
        if e.get("unit") == "minute":
            gap = e["n"] * 60
            at = self.when(t)
            to = at + gap * (math.floor((now - at) / gap) + 1)
            return {**t, "at": to, "boot": self.clock.boot(), "up": self.clock.up() + to - now}
        wall = after(datetime.fromisoformat(t["wall"]), e, self.local(now))
        return {**t, "wall": wall.isoformat(), "fold": 0, "at": self._moment(wall)}

    def _words(self, t: dict, at: float, now: float) -> str:
        w = t["what"]
        s = (f"Your {t['kind']} is done" if t["kind"] == "timer" else f"This is your {t['kind']}") if not w else f"Time {w}" if w.lower().startswith("to ") else f"Time for {w}"
        return s + (f". It was due at {self.says(at)}" if now - at > LATE else "")

    def start(self, ring: Callable[[Rung], None] | None = None) -> None:
        """This process is the one that rings from now on. `ring` comes in a thread of its own."""
        self.own()
        self.arm()
        threading.Thread(target=self._watch, args=(ring,), name="timers", daemon=True).start()

    def _watch(self, ring: Callable[[Rung], None] | None) -> None:
        while not self._over.is_set():
            self._look.clear()
            try:
                for r in self.due():
                    threading.Thread(target=self._ring, args=(r, ring), name="ring", daemon=True).start()
                left = min((self.when(t) for t in self._data()["timers"] if (t["id"], t["at"]) not in self._done), default=math.inf) - self.clock.now()
            except Exception:                   # nothing may end this thread: the next look may go well
                left = 5
            # Python's own waiting stands still while the PC sleeps, and the clock may be set, so it looks again now and then.
            self.clock.wait(self._look, max(.01, min(left, 1 if left < 60 else 5)))

    def _ring(self, r: Rung, ring: Callable[[Rung], None] | None) -> None:
        """The sound begins, and a moment later the program shows and says it. Neither can keep the other from happening."""
        if self.bell:
            threading.Thread(target=self.bell.ring, args=(r, lambda: self.snooze(SNOOZE, r.timer["id"])), name="bell", daemon=True).start()
            if ring:
                self._over.wait(1)
        if ring:
            ring(r)

    def own(self) -> bool:
        """Only one process rings while it runs. Gone with the process, however that ends."""
        if self._owner is not None:
            return True
        f = os.open(self.store.at / ".ringing.lock", os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o600)
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(f)
            return False
        self._owner = f
        return True

    def arm(self) -> None:
        """Tells systemd about the next one, without keeping anybody waiting."""
        self._arms = [a for a in self._arms if a.is_alive()]
        if len(self._arms) < 2:                 # one that runs may have looked already, one that waits has not
            t = threading.Thread(target=self._arm, name="arm")
            self._arms.append(t)
            t.start()

    def _arm(self) -> None:
        with self._arming:
            try:
                self.later.set(min((self.when(t) for t in self._data()["timers"]), default=None))
            except Exception:
                pass                            # then it rings while the program runs. facts() and the doctor say so

    def close(self) -> None:
        self._over.set()
        self._look.set()
        for t in self._arms:
            t.join(6)
        if self.bell:
            self.bell.hush()
        if self._owner is not None:
            os.close(self._owner)
            self._owner = None


# ---- while the program is closed ----

def command(args: list[str], timeout: float = 5) -> tuple[int, str]:
    try:
        r = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=timeout, text=True, errors="replace")
        return r.returncode, r.stdout
    except (OSError, subprocess.TimeoutExpired):
        return 127, ""


class Later:
    """One timer of systemd for the next moment. When it fires, it starts this file, which rings and sets the one after it."""

    def __init__(self, at: Path, run: Callable[[list[str]], tuple[int, str]] = command):
        self.at, self.run = Path(at), run
        self.name = f"terppilot-bell-{zlib.crc32(str(self.at.resolve()).encode()):08x}"        # two folders, two bells
        self._works: bool | None = None
        self._now: float | None = -1
        self._lock = threading.Lock()

    def works(self) -> bool:
        with self._lock:
            if self._works is None:
                self._works = bool(self.run is not command or shutil.which("systemd-run") and os.environ.get("XDG_RUNTIME_DIR")) and self.run(["systemctl", "--user", "show", "--property=Version"])[0] == 0
            return self._works

    # ---- for after a restart of the PC

    def files(self) -> tuple[Path, Path]:
        """The service, and the link that starts it at sign-in."""
        at = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "systemd/user"
        return at / f"{self.name}.service", at / "default.target.wants" / f"{self.name}.service"

    def env(self) -> dict[str, str]:
        env = {"TERPPILOT_FOLDER": str(self.at), "PYTHONPATH": str(Path(__file__).resolve().parents[2]), "PYTHONSAFEPATH": "1"}
        return env | {k: os.environ[k] for k in ("TERPPILOT_HOME", "XDG_DATA_HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "LANG", "TZ") if os.environ.get(k)}

    def lasts(self, on: bool) -> bool:
        """Keeps it, or takes it away. False if it could not be written."""
        file, link = self.files()
        said = lambda v: '"' + v.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%") + '"'
        try:
            if not on:
                link.unlink(missing_ok=True)
                file.unlink(missing_ok=True)
                return True
            text = ("# TerpPilot made this because a timer is set, and takes it away with the last one.\n[Unit]\nDescription=TerpPilot's timers, after a restart\n\n[Service]\n"
                    + "".join(f"Environment={said(f'{k}={v}')}\n" for k, v in self.env().items() if v.isprintable())
                    + f"ExecStart={said(sys.executable).replace('$', '$$')} -m terp.services.timers arm\n\n[Install]\nWantedBy=default.target\n")
            if not file.is_file() or file.read_text("utf-8") != text:
                link.parent.mkdir(parents=True, exist_ok=True)
                tmp = file.with_name(f".{file.name}-{os.getpid()}")
                tmp.write_text(text, "utf-8")
                os.replace(tmp, file)
            if not link.is_symlink():
                link.symlink_to(file)
            return True
        except OSError:
            return False

    def there(self) -> list[str]:
        out = self.run(["systemctl", "--user", "list-units", "--all", "--plain", "--no-legend", "--type=timer", self.name + "-*"])[1]
        return [w for line in out.splitlines() for w in line.split()[:1] if w.startswith(self.name + "-") and w.endswith(".timer")]

    def set(self, at: float | None) -> None:
        at = None if at is None else math.ceil(at)
        if at == self._now or not self.works():
            return
        old = self.there()
        self._now = at
        self.lasts(at is not None)
        if at is not None:
            base = ["systemd-run", "--user", "--quiet", "--collect", f"--unit={self.name}-{at}-{uuid.uuid4().hex[:4]}", "--description=TerpPilot rings a timer",
                    "--on-calendar=" + datetime.fromtimestamp(at, timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"), "--timer-property=AccuracySec=1s"]
            rest = [f"--setenv={k}={v}" for k, v in self.env().items()] + ["--", sys.executable, "-m", "terp.services.timers", "ring"]
            # When somebody sets the clock, or it is another zone, it looks as well: then the moment may be another one.
            if self.run(base + ["--on-clock-change", "--on-timezone-change"] + rest)[0] and self.run(base + rest)[0]:
                self._now, self._works = -1, None
                return                          # the old ones stay
        if old:
            self.run(["systemctl", "--user", "stop", *old])


# ---- the sound and the notification ----

class Bell:
    PLAYERS = (("pw-play",), ("paplay",), ("canberra-gtk-play", "-f"), ("ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"), ("aplay", "-q"))
    NAMES = dict(alarm=("alarm-clock-elapsed", "phone-incoming-call", "complete"), other=("complete", "alarm-clock-elapsed", "bell"))

    def __init__(self, sound: Callable[[], bool] = lambda: True):
        self.sound = sound                      # does the user want to hear it?
        self._ringing: dict[threading.Event, tuple[dict, float]] = {}          # what rings, and until when it counts
        self._lock = threading.Lock()
        self.trouble = ""

    def ring(self, r: Rung, snooze: Callable[[], Any] | None = None, wait: float = 0) -> None:
        """Shows it and plays it. `wait`: how many seconds this may stay to hear about a press on Snooze. 0: a thread does."""
        quiet = threading.Event()
        with self._lock:
            for old, (_, end) in list(self._ringing.items()):
                if end < time.monotonic():
                    self._ringing.pop(old, None)
            self._ringing[quiet] = r.timer, math.inf
        t = threading.Thread(target=self.show, args=(r, snooze, quiet, wait or 1800), name="notification", daemon=True)
        t.start()
        if self.sound() and not r.quiet:
            self.play(r.timer["kind"], quiet)
        with self._lock:
            self._ringing[quiet] = r.timer, time.monotonic() + SAYING
        if wait:
            t.join(wait)

    def rings(self) -> list[dict]:
        """The timers that can be heard, or could be when the user began to say "stop the alarm"."""
        with self._lock:
            return [t for quiet, (t, end) in self._ringing.items() if not quiet.is_set() and time.monotonic() < end]

    def hush(self, only: list[dict] | None = None) -> None:
        """Stop only the selected occurrences. Another may have started since rings()."""
        selected = None if only is None else {(t["id"], t["at"]) for t in only}
        with self._lock:
            for quiet, (t, _) in self._ringing.items():
                if selected is None or (t["id"], t["at"]) in selected:
                    quiet.set()

    def play(self, kind: str, quiet: threading.Event) -> bool:
        """An alarm rings for up to a minute, the others three times."""
        names = self.NAMES["alarm" if kind == "alarm" else "other"]
        roots = [Path(p) / "sounds/freedesktop/stereo" for p in [os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share", *(os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")] if str(p)]
        file = next((f for n in names for r in roots for f in (r / f"{n}.oga", r / f"{n}.ogg", r / f"{n}.wav") if f.is_file()), None)
        end, times = time.monotonic() + (60 if kind == "alarm" else 12), 0
        while time.monotonic() < end and times < (100 if kind == "alarm" else 3) and not quiet.is_set():
            if not self._once(file, quiet):
                return times > 0
            times += 1
            quiet.wait(.35)
        return times > 0

    def _once(self, file: Path | None, quiet: threading.Event) -> bool:
        for player in self.PLAYERS:
            if not (exe := shutil.which(player[0])):
                continue
            for f in ([file] if file and player[0] != "aplay" else []) + [self.own()]:
                try:
                    p = subprocess.Popen([exe, *player[1:], str(f)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                except OSError:
                    continue
                end = time.monotonic() + 10
                while p.poll() is None and time.monotonic() < end and not quiet.wait(.05):
                    pass
                if p.poll() is None:
                    p.kill()
                    p.wait()
                    return True
                if p.returncode == 0:
                    return True
        self.trouble = "no program here could play a sound"
        return False

    @staticmethod
    def own() -> Path:
        """Two soft tones, for a PC without a sound theme."""
        at = folder("cache") / "bell.wav"
        if not at.exists():
            rate, out = 44100, array("h")
            for hz in (880, 1174.7):
                n = int(rate * .32)
                out.extend(int(9000 * math.exp(-4 * i / n) * min(1, i / 200) * math.sin(2 * math.pi * hz * i / rate)) for i in range(n))
            tmp = at.with_name(f".bell-{os.getpid()}-{threading.get_ident()}")
            with wave.open(str(tmp), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(rate)
                w.writeframes(out.tobytes())
            os.replace(tmp, at)
        return at

    @staticmethod
    def ready() -> bool:
        """Is anybody there who shows notifications? Right after signing in it takes a moment."""
        return command(["gdbus", "call", "--session", "--timeout", "3", "--dest", "org.freedesktop.Notifications", "--object-path", "/org/freedesktop/Notifications", "--method", "org.freedesktop.Notifications.GetCapabilities"])[0] in (0, 127)

    def show(self, r: Rung, snooze: Callable[[], Any] | None, quiet: threading.Event, wait: float) -> bool:
        """A notification that stays until somebody closes it, with a button to be reminded again."""
        address = os.environ.get("DBUS_SESSION_BUS_ADDRESS") or Path(os.environ.get("XDG_RUNTIME_DIR") or "/nowhere", "bus").exists()
        if not address:
            self.trouble = "there is no session bus, so no notification can be shown"
            return False
        try:
            import gi
            gi.require_version("Gio", "2.0")
            from gi.repository import Gio, GLib
        except (ImportError, ValueError):
            code, _ = command(["notify-send", "-a", "TerpPilot", "-u", "critical", "--", "TerpPilot", r.words])
            return code == 0
        name, path = "org.freedesktop.Notifications", "/org/freedesktop/Notifications"
        from .bus import Bus, Refused
        own = Bus()                             # gives up on a bus that says nothing, and does not end the program with the bus
        ctx = GLib.MainContext.new()
        ctx.push_thread_default()                # the answers come to this thread
        subs, bus, done, got = [], None, [], []
        try:
            bus = own.link()
            ask = lambda what, args, to: bus.call_sync(name, path, name, what, args, GLib.VariantType(to), 0, 4000, None).unpack()
            caps = ask("GetCapabilities", None, "(as)")[0]

            def heard(_c, _s, _p, _i, signal, args, *_):
                a = args.unpack()
                (got if signal == "ActionInvoked" else done).append(a)
            for s in ("ActionInvoked", "NotificationClosed"):
                subs.append(bus.signal_subscribe(name, name, s, path, None, 0, heard))
            stays = "actions" in caps
            hints = {"urgency": GLib.Variant("y", 2), "suppress-sound": GLib.Variant("b", True), "desktop-entry": GLib.Variant("s", "terppilot"), "category": GLib.Variant("s", "x-terppilot.timer")}
            text = html.escape(r.words, quote=False) if "body-markup" in caps else r.words
            title = "TerpPilot" if r.quiet else {"alarm": "Alarm", "reminder": "Reminder"}.get(r.timer["kind"], "Timer")
            actions = ["snooze", f"Again in {SNOOZE} minutes", "stop", "Okay"] if stays and snooze else []
            id_ = ask("Notify", GLib.Variant("(susssasa{sv}i)", ("TerpPilot", 0, "alarm-symbolic", title, text, actions, hints, 0)), "(u)")[0]
            end = time.monotonic() + (wait if stays else 0)
            while time.monotonic() < end:
                while ctx.iteration(False):
                    pass
                if key := next((a[1] for a in got if a[0] == id_), None):
                    quiet.set()
                    if key == "snooze" and snooze:
                        try:
                            snooze()
                        except Trouble as e:
                            self.trouble = str(e)
                    bus.call_sync(name, path, name, "CloseNotification", GLib.Variant("(u)", (id_,)), None, 0, 2000, None)
                    break
                if any(a[0] == id_ for a in done):
                    quiet.set()
                    break
                time.sleep(.1)
            return True
        except Refused as e:
            self.trouble = f"no notification could be shown: {e}"
            return False
        except GLib.Error as e:
            self.trouble = f"no notification could be shown ({Gio.DBusError.get_remote_error(e) or 'no answer'})"
            return False
        finally:
            for s in subs:
                bus.signal_unsubscribe(s)
            if bus and not bus.is_closed():
                try:
                    bus.close_sync(None)
                except GLib.Error:
                    pass
            own.close()
            while ctx.iteration(False):             # GLib tidies up in here. Without it a file would stay open for each timer that rang
                pass
            ctx.pop_thread_default()


def main(argv: list[str]) -> int:
    if argv == ["try"]:
        later = Later(folder())
        later.name += "-try"
        if not later.works():
            print("There is no systemd user session here, so timers ring only while TerpPilot runs.")
            return 1
        code, _ = command(["systemd-run", "--user", "--quiet", "--collect", f"--unit={later.name}", "--on-active=10s", "--timer-property=AccuracySec=1s", f"--setenv=PYTHONPATH={Path(__file__).resolve().parents[2]}",
                           "--", sys.executable, "-m", "terp.services.timers", "test"])
        print("In ten seconds there should be a sound and a notification." if code == 0 else "systemd did not take it.")
        return code
    from .store import Settings
    bell = Bell(lambda: bool(Settings().sounds))
    if argv == ["test"]:
        bell.ring(Rung(dict(id="", what="", kind="timer"), 0, "Timers reach you, also while TerpPilot is closed"), None, 15)
        return 0
    if argv not in (["ring"], ["arm"]):
        print(__doc__)
        return 2
    at = os.environ.get("TERPPILOT_FOLDER")
    timers = Timers(Store(at) if at else Store(), bell=bell)
    if argv == ["arm"]:
        timers.arm()
        end = time.monotonic() + 180
        while any(timers.when(t) <= time.time() for t in timers._data()["timers"]) and not bell.ready() and time.monotonic() < end:
            time.sleep(2)
    if not timers.own():                        # the program runs and rings itself. If it hangs, this does
        end = time.monotonic() + 8
        while any(timers.when(t) <= time.time() for t in timers._data()["timers"]):
            if time.monotonic() > end:
                break
            time.sleep(.5)
        else:
            timers.arm()
            timers.close()
            return 0
    else:
        os.close(timers._owner)                 # the program may start while this rings
        timers._owner = None
    rung = timers.due()
    timers.arm()
    threads = [threading.Thread(target=bell.ring, args=(r, lambda r=r: timers.snooze(SNOOZE, r.timer["id"]), 600)) for r in rung]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    timers.close()
    if bell.trouble:
        print(bell.trouble, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
