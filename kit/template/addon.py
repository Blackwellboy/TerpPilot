"""Rolls dice and flips coins. A small add-on that shows every part of one: change it into yours."""
import random
import re

NUMBERS = dict(a=1, one=1, two=2, three=3, four=4, five=5, six=6)


class Addon:
    DO = {"dice"}                       # the step names it answers to. They must not exist yet
    # What the planner reads. One line per form, then only the rules it gets wrong without them. The shorter, the better it is followed.
    PROMPT = """
    You can roll dice and flip a coin, only when the user asks for it:
    {"do":"dice","sides":6,"n":2}      two dice. A coin is {"do":"dice","sides":2}. What came up is told to the user by itself.
    """

    def __init__(self, host):           # quick, under 50 ms. Anything slow belongs in a thread or at first use
        self.host = host

    def serve(self, step, window):
        """Do it. Give back a short text when there is something to tell, or nothing. Raise an error in plain words when it did not work."""
        sides, n = int(step.get("sides") or 6), int(step.get("n") or 1)
        if not 2 <= sides <= 1000 or not 1 <= n <= 20:
            raise ValueError("that is not a roll I can make")
        came = [random.randint(1, sides) for _ in range(n)]
        if sides == 2:
            return ", ".join("Heads" if x == 1 else "Tails" for x in came) + "."
        return " and ".join(map(str, came)) + (f", {sum(came)} together." if n > 1 else ".")

    def quick(self, text, window):
        """The user's words, in small letters without punctuation. A step when it is certain, so no model is needed. Under 2 ms.
        Numbers have lost their point and sign here. WHOLE = True beside DO gives the words as they were said."""
        if re.fullmatch(r"(?:flip|toss) a coin", text):
            return dict(do="dice", sides=2)
        m = re.fullmatch(r"roll (a|one|two|three|four|five|six) (?:die|dice)", text)
        return dict(do="dice", sides=6, n=NUMBERS[m[1]]) if m else None

    def way_back(self, step):           # for "undo that": {} because a roll changes nothing, so it goes to what was done before
        return {}

    def told(self, step):               # what the bar shows for this step
        return "Flipped a coin" if step.get("sides") == 2 else "Rolled the dice"

    def around(self):                   # what the planner should know right now, in one line, or nothing
        return ""

    def stop(self):                     # the user said stop: end what it is doing, at once
        pass

    def close(self):
        pass
