"""Clicking what has no name: when is the picture of the window looked at, what is asked before the click, and what counts as proof after it.

    python lab/look_test.py        a pretend window, a pretend model and a pretend pair of eyes. Nothing real is opened or pressed
"""
import base64
import io
import json
import sys
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
from PIL import Image, ImageDraw
import app, checks, eyes, native, pilot
good = []


def check(name, ok, seen=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


class Eye:
    """Who looks at the picture. things: what is where, as {words in the description: (x, y)}. down: the server does not answer."""
    def __init__(self, things, harmful=(), wrong=(), names=None, down=False, proof=True):
        self.things, self.harmful, self.wrong, self.names, self.down, self.proof, self.asked = things, harmful, wrong, names or {}, down, proof, []
    def near(self, at): return next((w for w, (x, y) in self.things.items() if abs(x - at[0]) < 12 and abs(y - at[1]) < 12), None)
    def point(self, image, target):
        self.asked.append(target)
        if self.down: raise ConnectionError("nobody there")
        return next((at for w, at in self.things.items() if w in target.casefold()), None)
    def harmless(self, image, at): return self.near(at) not in self.harmful
    def fits(self, image, at, goal):
        self.asked.append(("fits", at)); return self.near(at) is not None and self.near(at) not in self.wrong
    def called(self, image, at): return self.names.get(self.near(at), f"{self.near(at)} icon")
    def proves(self, image, at, goal): self.asked.append("proof"); return self.proof


class Win(pilot.Window):
    """A page. rows: its controls as (role, label, place). A press is kept, and may change the page."""
    def __init__(self, rows, eye, press=lambda w: None):
        self.at, self.blind, self.url, self.app, self.title = dict(pid=1, window_id=1), False, "https://a.example/", "x.exe", "Clips"
        self.list, self.eyes, self.pressed, self.press, self.words, self.over_, self.body = list(rows), eyes.Eyes(pointer=eye), [], press, [], None, []
        self.hands = Fake(call=lambda tool, **k: dict(ok=True, text="", image=self.picture(), data=dict(window_bounds=dict(x=100, y=100)))); self.read()
    def picture(self):
        im = Image.new("RGB", (400, 300), "white"); d = ImageDraw.Draw(im); at = self.pressed[-1] if self.pressed and self.press else None
        for x in range(20, 400, 40): d.rectangle((x, 20, x + 20, 40), fill="black" if at and abs(at[0] - 100 - x - 10) < 12 else "grey")
        out = io.BytesIO(); im.save(out, "PNG"); return base64.b64encode(out.getvalue()).decode()
    def read(self):
        self.rows = {i: dict(role=r, label=t, value="", enabled=True, selected=None, hint="", web=True, id=i, at=(100 + a, 100 + b, 100 + c, 100 + d)) for i, (r, t, (a, b, c, d)) in enumerate(self.list, 1)}
        self.body = list(self.rows.values()); self.text = "\n".join([t for _, t, _ in self.list] + self.words); return self
    def tap(self, x, y): self.pressed.append((x, y)); self.press and self.press(self)
    def click(self, r): self.pressed.append((r["at"][0] + 10, r["at"][1] + 10, r["label"])); self.press and self.press(self)
    def point(self, r): return (r["at"][0] + r["at"][2]) // 2, (r["at"][1] + r["at"][3]) // 2
    def covered(self, r, x, y): return False
    def over(self, r, x, y): return self.over_
    def hover(self, *a): pass
    def settle(self, *a): return self
    def describe(self): return "Window"
    def signature(self, step): return "same"
    def awake(self, r): return True


def go(goal, window, *answers, yes=True):
    told, asked = [], []
    class Brain:
        def ask(b, prompt, feed): told.append(prompt); feed("\n".join(map(json.dumps, answers[min(len(told), len(answers)) - 1])) + "\n"); return {}
    one = pilot.TerpPilot(window.hands, Brain(), lambda what, chosen: asked.append(what) or yes)
    r = one.run(goal, window, 5, Fake(describe=lambda w: "", current=lambda: None, has=lambda n: False, running=lambda n: None, elsewhere=lambda *a: None), [])
    return Fake(r=r, status=r["status"], say=r["say"], told=told, asked=asked, pressed=window.pressed)


icon = lambda n: ("Button", "", (20 + 40 * n, 20, 40 + 40 * n, 40))
at = lambda n: (30 + 40 * n, 30)
fail, ask = dict(do="fail", say="There is no such button."), dict(do="ask", say="Which button do you mean?")
done = lambda *shows: dict(do="done", expect=[dict(shows=s) for s in shows], say="Done.")
words = lambda text: lambda w: w.words.append(text)


def by_itself():
    w = Win([icon(0), icon(1)], e := Eye(dict(scissors=at(1)))); w.press = words("Cut in two"); r = go("click the scissors", w, [fail], [done("Cut in two")])
    check("the model gives up, and the program looks at the picture and clicks", r.status == "done" and r.pressed == [(170, 130, "")] and "looked at a picture" in r.told[1], (r.r, r.pressed, r.told[1:]))
    w = Win([("Text", "Clips", (0, 0, 60, 15))], Eye(dict(scissors=at(1)))); w.press = words("Cut in two"); r = go("click the scissors", w, [fail], [done("Cut in two")])
    check("also when the list does not have the icon at all", r.status == "done" and r.pressed == [(170, 130)], (r.r, r.pressed))
    w = Win([icon(0), icon(1)], e := Eye({})); r = go("click the scissors", w, [fail]); check("what is not in the picture is not clicked, and it gives up", r.status == "fail" and not r.pressed and e.asked, (r.r, r.pressed))
    w = Win([icon(0), icon(1)], Eye(dict(scissors=at(1)), wrong=["scissors"])); r = go("click the scissors", w, [fail]); check("nor what does not fit his words", r.status == "fail" and not r.pressed, (r.r, r.pressed))
    w = Win([icon(0), icon(1)], Eye(dict(scissors=at(1)), down=True)); r = go("click the scissors", w, [fail]); check("nobody there to look: it gives up as before", r.status == "fail" and not r.pressed, r.r)
    w = Win([icon(0)], e := Eye(dict(tell=at(0)))); r = go("tell me what the price is", w, [fail]); check("a question is not something to click", r.status == "fail" and not r.pressed and not e.asked, (r.r, e.asked))
    w = Win([icon(0), icon(1)], Eye(dict(scissors=at(1)))); w.press = words("Cut in two"); r = go("click the scissors", w, [ask], [dict(do="point", target="scissors icon"), done("Cut in two")])
    check("when it asks, it is told what is in the picture, and decides", r.status == "done" and "found this: 'scissors icon'" in r.told[1] and len(r.pressed) == 1, (r.r, r.told[1:]))
    w = Win([icon(0), icon(1)], Eye(dict(scissors=at(1)))); r = go("click the scissors", w, [ask]); check("and it may still ask him", r.status == "ask" and not r.pressed, r.r)
    same = [("Text", "Ada", (0, 100, 40, 120)), ("Button", "Edit", (50, 100, 90, 120)), ("Text", "Max", (0, 200, 40, 220)), ("Button", "Edit", (50, 200, 90, 220)), icon(0)]
    w = Win(same, e := Eye(dict(edit=at(0)))); r = go("press edit", w, [dict(do="click", id=2)]); check("the program's own question between two of one name is not talked away", r.status == "ask" and "Ada" in r.say and not r.pressed and not e.asked, (r.r, e.asked))


def asks_first():
    trash = lambda **k: Win([icon(0), icon(1)], Eye(dict(photo=at(1)), names=dict(photo="red trash can"), **k))
    w = trash(harmful=["photo"]); r = go("get rid of this photo", w, [fail], yes=False)
    check("a harmful one asks first, and the question says what is there", r.asked == ['Click what I found for "get rid of this photo". It looks like: red trash can'] and not r.pressed and r.status == "declined", (r.asked, r.r))
    w = trash(); r = go("delete this photo", w, [fail], yes=False); check("his own words are enough to ask", len(r.asked) == 1 and "red trash can" in r.asked[0] and not r.pressed, r.asked)
    w = Win([("Button", "Delete", (20, 20, 40, 40)), icon(1)], Eye(dict(photo=at(0)))); r = go("get rid of this photo", w, [fail], yes=False); check("if it has a name after all, that name asks", r.asked == ["Delete"] and not r.pressed, (r.asked, r.r))
    w = Win([("Button", "Move", (20, 20, 40, 40)), icon(1)], Eye(dict(photo=at(0)))); r = go("delete this photo", w, [fail], yes=False); check("and the question gives that name", len(r.asked) == 1 and r.asked[0].endswith("It looks like: Move"), r.asked)


def instead_of_a_number():
    w = Win([icon(0), icon(1)], e := Eye(dict(scissors=at(1)))); w.press = words("Cut"); r = go("click the scissors", w, [dict(do="click", id=1), done("Cut")])
    check("a number without a name is not trusted: the picture says which", r.pressed == [(170, 130, "")] and r.status == "done", (r.r, r.pressed))
    w = Win([icon(0), icon(1), ("Button", "Split clip", (100, 20, 120, 40))], Eye(dict(scissors=at(1)))); w.press = words("Cut"); r = go("click the scissors", w, [dict(do="click", id=3)], [dict(do="point", target="scissors"), done("Cut")])
    check("a name that has nothing to do with his words is looked at first", r.pressed == [(170, 130, "")] and "has nothing to do" in r.told[1], (r.r, r.pressed, r.told[1:]))
    w = Win([icon(0), ("Button", "Split clip", (100, 20, 120, 40))], Eye(dict(split=at(2)))); w.press = words("Cut"); r = go("click the scissors", w, [dict(do="click", id=2), done("Cut")])
    check("and pressed when it looks right", r.pressed == [(210, 130, "Split clip")] and r.status == "done", (r.r, r.pressed))
    w = Win([icon(0), ("Button", "Split clip", (100, 20, 120, 40))], Eye({})); w.press = words("Cut"); r = go("click the scissors", w, [dict(do="click", id=2)], [dict(do="click", id=2), done("Cut")]); check("the model may insist", r.pressed == [(210, 130, "Split clip")], (r.r, r.pressed))
    w = Win([icon(0), ("Button", "Scissors", (100, 20, 120, 40))], e := Eye({})); w.press = words("Cut"); r = go("click the scissors", w, [dict(do="click", id=2), done("Cut")]); check("a name that fits costs no look", r.status == "done" and not e.asked, (r.r, e.asked))


def what_proves_it():
    point, only = dict(do="point", target="scissors"), [dict(do="done", say="Cut.", expect=[dict(changed=2)])]
    w = Win([icon(0), icon(1)], e := Eye(dict(scissors=at(1)))); r = go("click the scissors", w, [point] + only); check("it changed at the spot, and the picture shows what he wanted: done", r.status == "done" and "proof" in e.asked and len(r.told) == 1, (r.r, e.asked))
    w = Win([icon(0), icon(1)], Eye(dict(scissors=at(1)), proof=False)); r = go("click the scissors", w, [point] + only, only)
    check("something changed, but nothing shows that it was the right thing: not called done", r.status == "unproven" and "cannot see" in r.say and "not that it is what he wants" in r.told[1] and len(r.pressed) == 1, (r.r, r.pressed))
    for how, end in (("without a check", dict(do="done", say="Cut.")), ("without a word", dict(do="done"))):
        w = Win([icon(0), icon(1)], Eye(dict(scissors=at(1)), proof=False)); r = go("click the scissors", w, [point, end], [end]); check(f"nor {how}", r.status == "unproven" and len(r.pressed) == 1, r.r)
    w = Win([icon(0), icon(1)], e := Eye(dict(scissors=at(1)), proof=False)); w.press = words("Cut in two"); r = go("click the scissors", w, [point] + only, [done("Cut in two")]); check("words that came with the click are proof", r.status == "done", r.r)
    w = Win([icon(0), icon(1)], e := Eye(dict(scissors=at(1)), proof=False)); w.press = words("Cut in two"); r = go("click the scissors", w, [point, done("Cut in two")]); check("and cost no second look", r.status == "done" and "proof" not in e.asked, (r.r, e.asked))
    w = Win([("Button", "Scissors", (100, 20, 120, 40))], e := Eye({}, proof=False)); r = go("click the scissors", w, [dict(do="click", id=1), dict(do="done", say="Cut.", expect=[dict(changed=1)])]); check("a click on a control with a name is judged as before", r.status == "done" and "proof" not in e.asked, (r.r, e.asked))


by_itself(); asks_first(); instead_of_a_number(); what_proves_it()
print(f"{sum(good)}/{len(good)}"); sys.exit(not all(good))
