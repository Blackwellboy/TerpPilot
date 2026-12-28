"""Turns a check box on or off. An add-on that acts in a window, reads back what came of it, and can be undone: change it into yours."""
import re
import time


class Addon:
    DO = {"acts"}
    PROMPT = """
    To turn a check box in this window on or off, so that it is looked at afterwards:
    {"do":"acts","box":"Dark mode","to":"on"}      or "off". "box" is its name as it stands in the window.
    """
    def __init__(self, host):
        self.host = host

    def find(self, window, name):
        """The one box of that name, as it is now. The numbers of a window change, so look it up again after each step."""
        window.read()
        same = [r for r in window.rows.values() if r["role"] == "CheckBox" and str(r["label"]).casefold() == name.casefold()]
        return same[0] if len(same) == 1 else None

    def serve(self, step, window):
        name, to = step.get("box"), step.get("to")
        if not isinstance(name, str) or not name.strip() or to not in ("on", "off"):
            raise RuntimeError("I did not get which box to turn on or off")
        if window is None:
            raise RuntimeError("no window is open in front")
        name, on = name.strip(), to == "on"
        row = self.find(window, name)
        if row is None or row["selected"] is None:
            raise RuntimeError(f"I see no single box called {name[:60]} here")
        if row["selected"] is on:
            return f"{row['label'][:60]} is {to} already."
        # The user is asked here when TerpPilot would ask. Their no comes as an error: let it through, and press nothing else.
        self.host.step(dict(do="click", id=row["id"]), window)
        end = time.monotonic() + 1.5            # a window can take a moment
        while not (now := self.find(window, name)) or now["selected"] is not on:
            if time.monotonic() > end:
                raise RuntimeError(f"I pressed {name[:60]}, but it did not turn {to}")
            time.sleep(.05)
        return f"{row['label'][:60]} is {to}."

    def quick(self, text, window):
        m = window is not None and re.fullmatch(r"turn the box (\w[\w ]{0,40}) (on|off)", text)
        return dict(do="acts", box=m[1], to=m[2]) if m else None

    def way_back(self, step):
        """What host.step presses or writes, TerpPilot writes down by itself, and "undo that" puts it back. {} says that there is nothing besides that.
        A step to take it back would turn it twice. Only what you change in another way needs one: see kit/kinds/keeps."""
        return {}

    def told(self, step):
        return f"Turned a box {step.get('to')}"
