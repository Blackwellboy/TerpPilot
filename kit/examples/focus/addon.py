"""A focus timer that keeps Windows quiet. The setting it changes is put back when the time is up, when the user ends it, when TerpPilot closes,
and, should TerpPilot ever be cut off in the middle, at its next start."""
import json
import re
import threading
import time

from . import quiet

NUMBERS = dict(five=5, ten=10, fifteen=15, twenty=20, thirty=30, forty=40, fifty=50, sixty=60, **{"twenty five": 25, "forty five": 45, "an hour": 60, "one hour": 60, "half an hour": 30, "two hours": 120, "ninety": 90})
LONG = rf"(\d+|{'|'.join(sorted(NUMBERS, key=len, reverse=True))})(?: ?minutes?)?"

LOOK = 20                                       # seconds: Windows' timers stand still while the PC sleeps, so the clock is looked at now and then


def many(minutes):
    n = max(1, round(minutes))
    return f"{n} minute{'s' * (n != 1)}"


class Addon:
    DO = {"focus"}
    PROMPT = """
    {"do":"focus","act":"start","minutes":25,"on":"the report"}  a focus time that also switches Windows' notifications off; 25 minutes when the user names none. "quiet":false leaves notifications on. A plain timer or reminder is timer
    {"do":"focus","act":"more","minutes":10}     longer. "left" tells how long it still is, "end" ends it and puts notifications back
    End with done and no expect.
    """

    def __init__(self, host):
        self.host, self.lock = host, threading.RLock()
        self.end, self.what, self.long, self.bell = 0.0, "", 0.0, None
        self.was = host.data / "was.json"       # what the setting was before. It is there only while the setting is changed
        self.loud()

    # ---- notifications ----------------------------------------------------
    def hush(self):
        """Switches them off and gives True when Windows says they are."""
        was = quiet.setting()
        if was == 0:
            return True                         # off already: by an earlier start, or by the user, and then they stay off afterwards too
        self.was.write_text(json.dumps(was), "utf-8")
        quiet.put(0)
        for _ in range(10):
            if quiet.off():
                return True
            time.sleep(.1)
        self.loud()                             # it did not take, so nothing stays changed either
        return False

    def loud(self):
        """Puts the setting back, unless the user has changed it since. True when they are on again because of it."""
        if not self.was.is_file():
            return False
        ours = quiet.setting() == 0
        if ours:
            try:
                was = json.loads(self.was.read_text("utf-8"))
            except ValueError:                  # the power went while it was written. It is only there when notifications were on
                was = 1
            quiet.put(was)
        self.was.unlink()
        return ours

    # ---- the time ---------------------------------------------------------
    def ring(self, minutes):
        """The end is this far from now."""
        self.end = time.time() + 60 * minutes
        self.wait()

    def wait(self):
        self.bell and self.bell.cancel()
        self.bell = threading.Timer(max(0, min(self.end - time.time(), LOOK)), self.up, [self.end])
        self.bell.daemon = True
        self.bell.start()

    def up(self, end):
        with self.lock:
            if end != self.end:
                return                          # it was made longer or ended just now
            if time.time() < end:
                return self.wait()
            said = f"Focus time is over: {many(self.long)}{self.on()}."
            try:
                said += " Notifications are back on." * self.finish()
            except OSError:
                said += " I could not switch notifications back on. The switch is in Windows' settings, under Notifications."
        self.host.say(said)

    def finish(self):
        self.bell and self.bell.cancel()
        self.end, self.bell = 0.0, None
        return self.loud()

    def on(self):
        return f" on {self.what}" if self.what else ""

    def serve(self, step, window):
        act = str(step.get("act") or "start")
        with self.lock:
            if act == "start":
                minutes = float(step.get("minutes") or 25)
                if not 1 <= minutes <= 480:
                    raise RuntimeError("a focus time is between one minute and eight hours")
                self.what, self.long = str(step.get("on") or "")[:60], minutes
                self.ring(minutes)
                told = f"Focus until {time.strftime('%H:%M', time.localtime(self.end))}{self.on()}."
                if step.get("quiet") is False:
                    return told + " Notifications are back on." * self.loud()
                return told + (" Notifications are off." if self.hush() else " Windows did not switch notifications off, so they still come.")
            if not self.end:
                raise RuntimeError("no focus time is running")
            left = max(0, self.end - time.time()) / 60
            if act == "more":
                more = float(step.get("minutes") or 10)
                if not 1 <= more <= 480:
                    raise RuntimeError("it can be made one minute to eight hours longer")
                self.long += more
                self.ring(left + more)
                return f"{many(left + more)} left."
            if act == "left":
                return f"{many(left)} left{self.on()}."
            if act == "end":
                return f"Focus ended after {many(self.long - left)}." + " Notifications are back on." * self.finish()
        raise RuntimeError(f"focus cannot {act}")

    def quick(self, text, window):
        m = re.fullmatch(rf"(?:let me |i want to |help me )?focus for {LONG}|(?:start |set )?(?:a )?{LONG} (?:of )?focus(?: time| timer| session)?|start (?:a )?focus (?:time|timer|session)(?: for {LONG})?|start (?:a )?pomodoro", text)
        if m:
            said = m[1] or m[2] or m[3]
            minutes = NUMBERS.get(said) or int(said or 25)
            return dict(do="focus", act="start", minutes=minutes) if 1 <= minutes <= 480 else None
        if re.fullmatch(r"(?:end|stop|cancel) (?:the |my )?(?:focus(?: time| timer| session)?|focusing|pomodoro)|i(?: am|'m) done focusing", text):
            return dict(do="focus", act="end")
        if re.fullmatch(r"how (?:much focus time|long) (?:is|do i have) left (?:to focus|of (?:my )?focus)|how much focus time (?:is|do i have|have i got) left", text):
            return dict(do="focus", act="left")
        return None

    def way_back(self, step):
        return {} if step.get("act") == "left" else None        # what only looks leaves "undo that" to what was done before it

    def told(self, step):
        return dict(more="Focus made longer", left="Looked at the focus time", end="Focus ended").get(step.get("act"), f"Focus for {many(float(step.get('minutes') or 25))}")

    def around(self):
        return f"Focus time: {many((self.end - time.time()) / 60)} left{self.on()}" if self.end else ""

    # There is no stop() on purpose. The user says "stop" to whatever happens in front of them; a focus time goes on until they end it.

    def close(self):
        with self.lock:
            self.finish()
