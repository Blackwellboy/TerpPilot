"""What can be taken back: the last things done, newest first, each with the one step that puts it back."""
import re
import time

import pc

SAID = re.compile(r"^(?:(?:okay|ok|no|wait|stop|actually|ugh|shit|oh|and|now|please|yo|terp) )*(?:undo(?: (?:that|it|this|what you (?:just )?did|all of (?:it|that)|that all of it))?|(?:put|change|turn|set) (?:it|that|them) back(?: (?:how|the way|where|to what|to how) (?:it|they) (?:was|were))?(?: before)?|"
                  r"go back to (?:what|how) (?:you had|it was|we had)(?: it)?(?: before)?(?: that)?|take (?:that|it) back|revert(?: (?:that|it))?|bring back (?:that|the) tab(?: i just closed| you just closed)?)(?: (?:please|bro|man|again))*$")
LOUDNESS = {"volume", "louder", "quieter", "mute", "unmute"}
AGE = 600


def before(step):
    """What has to be known before the step runs, to put it back later."""
    return pc.volume() if step["do"] == "pc" and step.get("act") in LOUDNESS else None


def inverse(step, was=None):
    """The step that takes this one back, or nothing."""
    do, act = step["do"], step.get("act")
    if do == "draw" and step.get("in") == "Paint":
        return dict(do="drag", act="undo", mine=True)
    if do == "draw":
        return None if step.get("undo") or step.get("clear") else dict(do="draw", undo=True)
    if do == "sketch":
        return dict(do="drag", act="undo", mine=True)              # the whole drawing, not its last stroke
    if do == "sys":
        return dict(do="sys", act="undo") if act in ("snap", "arrange", "desktop") else dict(do="sys", act="theme", to="light" if step.get("to") == "dark" else "dark") if act == "theme" else None
    if do == "media":
        return dict(do="media", act="undo") if act == "rename" else None
    if do == "remember":
        return dict(do="forget", note=step.get("note"))
    if do == "forget":
        return dict(do="remember", note=step.get("note"))
    if do == "timer":
        return dict(do="timer", cancel=step.get("for") or "Timer") if step.get("minutes") is not None else None
    if do == "habit":
        return (dict(do="habit", act="delete", name=step.get("name")) if act in ("routine", "keep") else dict(do="habit", act="unschedule", what=step.get("request")) if act == "schedule" else
                dict(do="habit", act="unwatch", what=step.get("what")) if act == "watch" else None)
    if do == "pc":
        now = pc.volume() if was else None
        if was and was != now:              # it was the PC's own sound, not a video's
            return dict(do="pc", act="volume", to=was[0], of="pc") if was[1] == now[1] else dict(do="pc", act="mute" if was[1] else "unmute", of="pc")
        return {"minimize": dict(do="pc", act="restore"), "maximize": dict(do="pc", act="restore"), "back": dict(do="pc", act="forward"), "forward": dict(do="pc", act="back"),
                "close tab": dict(do="key", keys="ctrl+shift+t"), "play": dict(do="pc", act="pause"), "pause": dict(do="pc", act="play")}.get(act)
    return None


class Past:
    def __init__(self):
        self.done, self.busy = [], False

    def keep(self, step, back, window):
        if step["do"] == "draw" and step.get("clear"):          # what is wiped off cannot be taken back one by one any more
            self.done = [d for d in self.done if d[1]["do"] != "draw"]
        if back and not self.busy:
            self.done = self.done[-19:] + [(time.time(), step, back, window)]

    def last(self):
        """The newest thing that can be put back, and how: (step, back, window). It is taken off the list."""
        while self.done:
            at, step, back, window = self.done.pop()
            if time.time() - at < AGE:
                return step, back, window
        return None
