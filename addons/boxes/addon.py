"""Ticks or clears many check boxes in the window in front.

One press at a time, and the window is read again after each: a list can move, a box can refuse, and one box can turn others.
There is no way_back here. What host.step presses, TerpPilot writes down by itself, and "undo that" turns back those boxes and no others.
"""
import re
import time

MOST = 60                                       # presses for one request
SPOKEN = re.compile(r"(?:(?P<on>tick|check)|(?P<off>untick|uncheck|clear)) (?:all|every one) (?:of )?(?:the |these |those )?(?:check ?|tick ?)?boxes(?: (?:here|(?:on|in) (?:this|the) (?:page|window|list|form)))?")
# Its state is not the point of such a box: with it the user agrees to something, and that is theirs to do
AGREES = re.compile(r"(?i)\b(?:i|we) (?:have read|understand|certify|declare|authori[sz]e|confirm|am (?:over|at least))\b|\b(?:agree|accept|consent)|\bterms\b|\bconditions\b|einverstanden|akzeptier|zustimm|\bAGB\b|j'accepte|\bacepto\b|\baccetto\b")
# This one turns all the others. Pressed again to take it back, it would also clear those that were ticked before
EVERY = re.compile(r"(?i)\W*(?:(?:(?:de|un)?select|(?:un)?check|(?:un)?tick|mark|toggle) (?:all|everything|none)\b.*|all|everything|alle(?:s)? (?:aus|ab)wählen)\W*")


def short(text):
    """The name of a box inside our own sentence."""
    text = " ".join(re.sub(r'["\u201c\u201d]', "", text).split())
    return text if len(text) <= 60 else text[:57].rsplit(" ", 1)[0] + "..."


def listed(x, what):
    """The names in a step, however the planner writes them: a text or a list of texts."""
    out = [x] if isinstance(x, str) else x or []
    if not isinstance(out, list) or not all(isinstance(n, str) for n in out):
        raise RuntimeError(f"I did not get which boxes you mean with {what}")
    return [" ".join(n.split()) for n in out if n.strip()]


def called(label, names):
    return any(re.search(rf"(?<!\w){re.escape(n)}(?!\w)", label, re.I) for n in names)


def boxes(window):
    """The check boxes that show now and have a name: {(name, which of that name): row}, and how many have none."""
    out, bare = {}, 0
    for row in window.rows.values():
        if row.get("role") != "CheckBox":
            continue
        name = " ".join(str(row.get("label") or "").split())
        if not name:
            bare += 1
        elif not EVERY.fullmatch(name):
            out[name, sum(k[0] == name for k in out)] = row
    return out, bare


class Addon:
    DO = {"boxes"}
    PROMPT = """
    You can tick or clear many check boxes of this window in one step. For one box, click it as always.
    {"do":"boxes","to":"on"}      all of them. "off" clears them
    {"do":"boxes","to":"off","but":["Necessary"]}      all but those with these words in their name. "with":["Monday"]: only those
    How many it was is told to the user by itself.
    """

    def __init__(self, host):
        self.host, self.over = host, False

    def serve(self, step, window):
        self.over = False
        if window is None:
            raise RuntimeError("no window is open in front")
        to = str(step.get("to")).casefold()
        if to not in ("on", "off", "true", "false"):
            raise RuntimeError("I did not get whether to tick the boxes or to clear them")
        on = to in ("on", "true")
        only, but = listed(step.get("with"), "with"), listed(step.get("but"), "but")
        window.read()
        there, bare = boxes(window)
        if not there:
            raise RuntimeError("I see no check boxes with a name in this window")
        for name in only + but:                 # before anything is pressed: a name that was misheard must not turn into "all"
            if not any(called(k[0], [name]) for k in there):
                raise RuntimeError(f"I see no box called {short(name)}, so I changed nothing")
        mine = lambda name: (not only or called(name, only)) and not called(name, but)
        theirs = {k[0] for k, r in there.items() if on and mine(k[0]) and AGREES.search(k[0]) and r.get("selected") is False}
        ours = lambda all_: [(k, r) for k, r in all_.items() if mine(k[0]) and k[0] not in theirs and r.get("enabled") is not False and r.get("selected") is (not on)]
        todo = ours(there)
        if len(todo) > MOST:
            raise RuntimeError(f"that would be {len(todo)} boxes, and I do {MOST} at most. Say which ones you mean")
        done = gone = 0
        for _ in todo:                          # no more than there were: ticking one can bring up new ones
            left = ours(there)
            if not left:
                break
            if self.over:
                raise RuntimeError(f"I stopped after {done + gone} of {len(todo)}")
            (name, _), row = left[0]
            there, went = self.turn(window, name, row["id"], left[0][0], there, ours, done + gone)
            done, gone = done + (not went), gone + went
        return self.said(on, done, gone, theirs, bare, len(ours(there)), [r for k, r in there.items() if mine(k[0])])

    def turn(self, window, name, id, key, before, ours, had):
        """Press one and look again. Gives the boxes as they are now, and whether this one went out of sight."""
        so_far = f" Before it I changed {had}." * bool(had)
        count = lambda all_: sum(k[0] == name for k, _ in ours(all_))
        self.host.step(dict(do="click", id=id), window)         # a no of the user's comes out of here as an error, and goes on to TerpPilot
        end = time.monotonic() + 1.5
        while True:
            window.read()
            now, _ = boxes(window)
            if count(now) < count(before):
                break
            if time.monotonic() > end:
                raise RuntimeError(f"I pressed {short(name)}, but it did not change.{so_far}")
            time.sleep(.05)
        others = [k[0] for k, r in now.items() if k != key and k[0] != name and k in before and r.get("selected") is not before[k].get("selected")]
        if others:
            raise RuntimeError(f"{short(name)} changed {short(others[0])} as well, so I stopped there.{so_far}")
        return now, sum(k[0] == name for k in now) < sum(k[0] == name for k in before)

    def said(self, on, done, gone, theirs, bare, left, all_):
        did, was = ("Ticked", "ticked") if on else ("Cleared", "clear")
        boxes = lambda n: f"{n} box{'es' * (n != 1)}"
        out = [f"{did} {boxes(done)}." if done else "" if gone or theirs else f"Nothing to do: all that I may change are {was} already."]
        if gone:
            out.append(f"I pressed {boxes(gone)} that then went out of sight.")
        if left:
            out.append(f"{boxes(left)} came up meanwhile, and I left {'it' if left == 1 else 'them'}.")
        if theirs:
            out.append(f"I left {short(sorted(theirs)[0])}" + (f" and {len(theirs) - 1} more" if len(theirs) > 1 else "") + " to you, because that agrees to something.")
        if off := sum(r.get("enabled") is False and r.get("selected") is (not on) for r in all_):
            out.append(f"{boxes(off)} cannot be changed here.")
        if odd := sum(r.get("selected") is None for r in all_):
            out.append(f"{boxes(odd)} did not say whether {'it is' if odd == 1 else 'they are'} ticked.")
        if bare:
            out.append(f"{boxes(bare)} without a name I left alone.")
        return " ".join(x for x in out if x)

    def quick(self, text, window):
        m = window is not None and SPOKEN.fullmatch(text)
        return dict(do="boxes", to="on" if m["on"] else "off") if m else None

    def way_back(self, step):
        """TerpPilot puts back the presses itself, and nothing else was changed here."""
        return {}

    def told(self, step):
        return "Ticked the boxes" if str(step.get("to")).casefold() in ("on", "true") else "Cleared the boxes"

    def stop(self):
        self.over = True
