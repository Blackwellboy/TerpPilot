"""Planner fixture shared by the simulated tests and the real Chrome exercise.
Keep the simulated Windows adapters out of the Chrome process.
"""
import json

GAME = "Play the entire chess game and win. I'm playing White."
PLAY = "e2 e4 g1 f3 f1 c4 b1 c3 f3 e5 c4 f7 c3 d5".split()


class Script:
    max_calls = 100
    name, long, short, slow, asking, dropped = "fixture", 10 ** 9, False, False, False, False

    def __init__(self, plan):
        self.plan, self.prompts, self.closed = plan, [], False

    def ask(self, text, on_text=None, picture=None):
        self.prompts.append(text)
        if self.closed or len(self.prompts) > self.max_calls:
            raise AssertionError("no more calls expected")
        action = self.plan(text)
        out = action if isinstance(action, str) else "".join(json.dumps(x) + "\n" for x in action)
        on_text(out)
        return dict(final=out, text=out, first=1, total=1)

    def gone(self): return False
    def drop(self): return True
    def close(self): self.closed = True
