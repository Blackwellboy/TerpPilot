"""Moving a YouTube video without a model: {"do":"film","by":30}, {"to":150}, {"skip":"ad"} (only the advert) or {"skip":"any"} (the advert, or else the video).

YouTube's own keys do it: J and L are ten seconds, the arrows five, a digit is that many tenths of the video. They are only pressed while the video's slider
has the cursor, because anywhere else they would be letters."""
from __future__ import annotations

import re
import time
from typing import Any, Callable

from .core import Rect, Row, Screen, Step, Trouble

PATIENCE = 8.0                          # seconds to wait for the Skip button of an advert
SKIPS = re.compile(r"skip(?: ads?)?", re.I)
SIGNS = re.compile(r"sponsored(?:\W.*)?|my ad cent(?:er|re)|ad(?: \d+ of \d+)?(?:\s*·.*)?|visit advertiser.*|video will play after ads?.*", re.I)
CLOCK = re.compile(r"\bof (?=\d)(?:(\d+) hours? ?)?(?:(\d+) minutes? ?)?(?:(\d+) seconds?)?$", re.I)


def slider(rows: list[Row]) -> Row | None:
    return next((r for r in rows if r.kind == "slider" and r.label.lower().startswith("seek")), None)


def skip_button(rows: list[Row]) -> Row | None:
    return next((r for r in rows if r.pressable and r.enabled and SKIPS.fullmatch(r.label.strip())), None)


def has_ad(rows: list[Row]) -> bool:
    """An advert runs in the video itself. Those beside it have the same words, so the place counts."""
    r = slider(rows)
    if not r or not r.frame or r.frame.w <= 0:
        return False
    f = r.frame
    player = Rect(f.x - 20, int(f.y - f.w * .75), f.w + 40, int(f.w * .75) + 70)
    return any(SIGNS.fullmatch(r.label.strip()) and r.frame and player.holds(r.frame.x, r.frame.y) for r in rows)


def length(rows: list[Row]) -> int | None:
    """How long the video is, as its clock says: "0 Minutes 2 Seconds of 10 Minutes 34 Seconds"."""
    for r in rows:
        if r.kind in ("button", "text", "slider") and (m := CLOCK.search(r.label if r.kind != "slider" else r.value)):
            return sum(int(v or 0) * n for v, n in zip(m.groups(), (3600, 60, 1)))
    return None


def near(n: int) -> int:
    """What the keys can do is every fifth second, so that is what is said as well."""
    return max(5, int(abs(n) / 5 + .5) * 5)


def _steps(n: int, back: bool = False) -> list[str]:
    n = near(n)
    return ["j" if back else "l"] * (n // 10) + (["left" if back else "right"] if n % 10 == 5 else [])


def keys_by(n: int) -> list[str] | None:
    return None if abs(n) > 900 else _steps(abs(n), n < 0)


def keys_to(n: int, long: int | None) -> list[str] | None:
    """To that moment, from anywhere in the video."""
    if n < 3:
        return ["0"]
    tenth = min(9, n * 10 // long) if n > 300 and long else 0
    rest = n - (tenth * long / 10 if tenth else 0)
    return None if rest > 900 else [str(tenth)] + (_steps(int(rest)) if rest >= 3 else [])


def lasting(n: int) -> str:
    return " ".join(f"{v} {w}{'' if v == 1 else 's'}" for v, w in ((n // 3600, "hour"), (n % 3600 // 60, "minute"), (n % 60, "second")) if v) or "0 seconds"


def _clock(n: int) -> str:
    return (f"{n // 3600}:{n % 3600 // 60:02d}" if n >= 3600 else str(n // 60)) + f":{n % 60:02d}"


def _number(v: Any) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def do(step: Step, s: Screen, read: Callable, rest: Callable[[float], None], serve: Callable[[Step], None]) -> str | None:
    """Gives what was done, "" when somebody else said it, or None when the video's controls are not there. `rest` waits, and raises Halt after a stop."""
    read(s)
    there, skip = _past_ad(s, read, rest), step.get("skip")
    if there and skip:
        return "Skipped the ad"
    if skip == "ad":
        raise Trouble("I see no ad to skip")
    if skip:
        serve(Step({"do": "pc", "act": "next"}))
        return ""
    bar = slider(s.rows)
    if not bar:
        return None
    long, before, by, to = length(s.rows), _number(bar.value), step.number("by"), step.number("to")
    far = Trouble("that is too far for me to move it")
    if to is not None and long is not None and to > long:
        raise Trouble(f"the video is only {lasting(long)} long")
    s.focus(bar)                                            # anywhere else these keys would be letters
    on = lambda: (f := s.focused()) is not None and f.id == bar.id
    for _ in range(10):
        if on():
            break
        rest(.04)

    def press(keys: list[str] | None) -> None:
        if keys is None:
            raise far
        for k in keys:
            rest(.015)
            if not on():
                raise Trouble("the video did not keep the cursor, so I stopped")
            s.key_press(k)

    def now() -> float | None:
        read(s)
        return _number(b.value) if (b := slider(s.rows)) else None
    if to is not None:
        press(keys_to(to, long))
    elif by:
        if keys := keys_by(by):
            press(keys)
        else:                                               # far: one step wakes the clock of the video, and from there it is a moment
            press(["left" if by < 0 else "right"])
            rest(.3)
            at = now()
            if at is None:
                raise far
            if long is not None and at + by > long:
                raise Trouble(f"the video is only {lasting(long)} long")
            press(keys_to(max(0, int(at) + by), long))
    else:
        return None
    end = time.monotonic() + 1.5
    while before is not None and (at := now()) is not None:     # done is only said of what was seen
        if abs(at - to) < 15 if to is not None else at != before or at < 1 or long is not None and at >= long - 1:
            break
        if time.monotonic() > end:
            raise Trouble("I pressed the video's keys, and it did not move")
        rest(.1)
    if to is None:
        return f"Moved {'back' if by < 0 else 'ahead'} {lasting(near(by))}"
    return "Started it over" if to < 3 else f"Moved to {_clock(near(to))}"


def _past_ad(s: Screen, read: Callable, rest: Callable[[float], None]) -> bool:
    """Presses Skip once there is one. Most adverts have it after five seconds, and short ones are over by then. Was there an advert?"""
    was = pressed = False
    end = time.monotonic() + PATIENCE
    while True:
        button = skip_button(s.rows)
        if not button and not has_ad(s.rows):
            return was
        was = True
        if button and not pressed:
            s.press(button)
            pressed = True
        if time.monotonic() > end:
            raise Trouble("I pressed Skip, and the ad is still there" if pressed else "an ad is playing, and YouTube does not let me skip it yet")
        rest(.2)
        read(s)
