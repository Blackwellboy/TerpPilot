"""Several requests in a row in one ordinary window with one text field, whose text changes between them. Does the model always know what is in it now?

    python lab/text_test.py        a pretend window and a pretend server. Nothing real is opened
"""
import json
import os
import re
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
os.environ.setdefault("OPENAI_API_KEY", "none")
import app, brain, page, pilot
good = []


def check(name, ok, seen=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


class Note(pilot.Window):
    """A text editor: a few menus and one field. Its numbers are only places in a list, and each reading ends the one before."""
    role = "Edit"
    def __init__(self, text="", title="Notes", more=0):
        super().__init__(None, 1, 7); self.now, self.title, self.app, self.reads, self.more, self.labels, self.options, self.menus = text, title, "notes.exe", 0, more, [], {}, []
    def read(self):
        self.reads += 1; self.snapshot = f"s{self.reads}"
        things = [dict(role="MenuItem", label=x) for x in ("File", "Edit", "View")] + [dict(role="Button", label=f"Style {n}") for n in range(self.more)]
        self.rows = dict(enumerate(things + [dict(role=self.role, label="Text", value=self.now)])); self.order = [(i, r["label"]) for i, r in self.rows.items()]
        self.text, self.blind, self.box = "File\nEdit\nView\n" + self.now, False, len(self.rows) - 1
        return self


class Talk:
    """A row of requests in one window, told to a real OpenBrain whose server is pretended. seen: for each question, all that was sent and what the field held then."""
    def __init__(self, window, room=32768, rules="Rules."):
        self.window, self.seen, self.answers, self.fail = window, [], [], 0
        self.brain = brain.OpenBrain("m", rules, "http://localhost:1/v1", context=room, client=Fake(chat=Fake(completions=Fake(create=self.answer))))
        self.one = pilot.TerpPilot(Fake(call=self.call), self.brain, lambda what, chosen: True)
        self.one.touch = lambda *a, **k: None; self.one.reflex = lambda *a, **k: None; self.one.pointed = lambda g: ""
    def answer(self, messages, **k):
        self.seen.append((json.loads(json.dumps(messages)), self.window.now))
        if self.fail:
            self.fail -= 1; raise RuntimeError("the server broke off")
        out = "\n".join(map(json.dumps, self.answers.pop(0) if self.answers else [dict(do="fail", say="no")]))
        return iter([Fake(usage=None, choices=[Fake(delta=Fake(content=out, refusal=None), finish_reason="stop")])])
    def call(self, tool, element_token="", value=None, **k):
        if element_token and element_token.split(":")[0] != self.window.snapshot: return dict(ok=False, ms=1, data={}, image=None, text="that token is out of date")
        if tool == "set_value": self.window.now = value
        return dict(ok=True, ms=1, data={}, image=None, text="")
    def ask(self, goal, *answers, talk=()):
        self.answers = list(answers); before = len(self.seen)
        r = self.one.run(goal, self.window, 6, Fake(describe=lambda w: "", current=lambda: self.window), talk)
        return Fake(r=r, status=r["status"], say=r["say"], told=self.seen[before:])


line = re.compile(r'\{"id": \d+, "role": "(?:Edit|Document)", "name": "Text".*')
last = lambda messages: messages[-1]["content"]


def knows(messages, text):
    """The newest question itself holds the field with all its text."""
    rows = line.findall(last(messages))
    return bool(rows) and json.loads(rows[-1]).get("value", "") == text


box = lambda w: w.box if hasattr(w, "box") else 3
put = lambda text, i=3, **more: dict(do="set", id=i, value=text, **more)
done = lambda *shows: dict(do="done", expect=[dict(shows=s) for s in shows], say="Done.")
fail = [dict(do="fail", say="The window is empty.")]


def adding():
    w = Note("milk\neggs"); t = Talk(w); r = t.ask("add bread and tea", [put("bread\ntea", add=True), done("bread")])
    check("add writes after what is there", w.now == "milk\neggs\nbread\ntea", w.now)
    t.one.past.done and t.one.take_back(); check("and undo takes only that out again", w.now == "milk\neggs", w.now)
    w = Note(""); t = Talk(w); t.ask("add bread", [put("bread", add=True), done("bread")]); check("into an empty one as well", w.now == "bread", w.now)
    w = Note("a\r\nb"); t = Talk(w); t.ask("add c", [put("c\nd", add=True), done("c")]); check("with the line ends that it has", w.now == "a\r\nb\r\nc\r\nd", w.now)


if __name__ == "__main__":
    for f in (adding,):
        try: f()
        except Exception as e: check(f.__name__, False, repr(e))
    print(f"{sum(good)}/{len(good)}"); sys.exit(not all(good))
