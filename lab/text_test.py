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


def in_a_row():
    for name, first, steps in [
      ("nothing changed", "milk", [("read it", None, fail), ("make it capitals", None, fail)]),
      ("he typed in between", "milk", [("read it", None, fail), ("make it capitals", "milk\neggs", fail), ("swap two lines", "eggs\nmilk", fail)]),
      ("another program cleared it", "milk", [("read it", None, fail), ("read it", "", fail), ("read it", "milk", fail)]),
      ("a step changed it", "milk", [("make it capitals", None, [put("MILK"), done("MILK")]), ("read it", None, fail)]),
      ("a step changed it and it was put back", "milk", [("clear it", None, [put(""), dict(do="done", expect=[dict(id=3, value="")], say="ok")]), ("make it capitals", "milk", fail)]),
      ("it was empty first", "", [("read it", None, fail), ("write milk", None, [put("milk"), done("milk")]), ("add two things", None, fail)]),
    ]:
        w = Note(first); t = Talk(w)
        for goal, text, answer in steps:
            if text is not None: w.now = text
            t.ask(goal, answer)
        check(f"every question holds the text: {name}", t.seen and all(knows(m, now) for m, now in t.seen), [(now, last(m)[-300:]) for m, now in t.seen if not knows(m, now)])
    w = Note("milk", more=120); t = Talk(w); t.ask("read it", fail); t.ask("read it", fail)
    check("and the rest of the window is still not sent twice", "Style 30" in last(t.seen[0][0]) and "Style 30" not in last(t.seen[1][0]) and "as described before" in last(t.seen[1][0]), last(t.seen[1][0]))
    w = Note("milk", more=120); t = Talk(w); r = t.ask("write eggs and tea", [put("eggs"), dict(do="look")], [put("eggs tea"), done("eggs tea")])
    check("so does a question in the middle of a request", len(r.told) == 2 and all(knows(m, now) for m, now in r.told) and r.status == "done", [last(m)[-300:] for m, _ in r.told])


def another():
    """Another window or tab with the very same title is not the one described before."""
    for name, more in (("short", 0), ("long", 120)):
        a, b = Note("milk", more=more), Note("milk", more=more); b.at = dict(pid=1, window_id=8); t = Talk(a); t.ask("read it", fail)
        t.window = b; t.ask("read it", fail); told = last(t.seen[-1][0])
        check(f"a second window with one title is told in full ({name})", "as described before" not in told and '"File"' in told and knows(*t.seen[-1]), told[:300])
        b.now = "eggs"; t.window = a; t.ask("read it", fail); t.window = b; t.ask("read it", fail); check(f"and so is going back and forth ({name})", all("as described before" not in last(m) and knows(m, now) for m, now in t.seen), [last(m)[:200] for m, _ in t.seen])
        a, b = Note("milk", more=more), Note("eggs", more=more); b.at = dict(pid=1, window_id=8); t = Talk(a)
        desk = Fake(describe=lambda w: "", current=lambda: t.window, view=lambda n, show=False: setattr(t, "window", b) or b); t.answers = [[dict(do="window", window=2)], fail]; t.one.run("read the other one", a, 6, desk, ())
        check(f"also in the middle of a request ({name})", len(t.seen) == 2 and "as described before" not in last(t.seen[1][0]) and knows(*t.seen[1]), last(t.seen[-1][0])[:300])
    n = Note("milk", more=120); n.url = "https://a.example/one"; t = Talk(n); t.ask("read it", fail); n.url += "#part"; t.ask("read it", fail); same = last(t.seen[-1][0]); n.url = "https://a.example/two"; t.ask("read it", fail)
    check("another address under one title is told in full, another place on the same page is not", "as described before" in same and "as described before" not in last(t.seen[-1][0]) and "Style 30" in last(t.seen[-1][0]), (same[:200], last(t.seen[-1][0])[:200]))
    n = Note("milk"); t = Talk(n); t.ask("read it", fail); t.ask("read it", fail); check("a short window is told in full with every request", "as described before" not in last(t.seen[-1][0]), last(t.seen[-1][0])[:200])


def forgotten():
    """What "as described before" points to has to be there still."""
    w = Note("milk", more=120); t = Talk(w, room=9000, rules="R" * 15000); wrong = []
    for n in range(14):
        t.ask(f"read it {n} " + "x" * 700, fail)
        m = t.seen[-1][0]
        if not any("Style 30" in x["content"] for x in m[1:]): wrong.append((n, len(m)))
    check("the brain forgets its oldest talk, and never the window it is pointed to", t.brain.cut and not wrong, (t.brain.cut, wrong))
    w = Note("milk", more=120); t = Talk(w); t.fail = 1; t.ask("read it"); t.ask("read it", fail)
    check("a question that broke off is not pointed to", "Style 30" in last(t.seen[-1][0]), last(t.seen[-1][0]))
    w = Note("milk", more=120); t = Talk(w); w.read(); w.want = ""                    # stop, and the next request comes while the old question is still on its way
    t.one.sent, t.one.window = 0, w; t.one.busy.acquire(); first = t.one.little(w.describe()); lines = pilot.queue.Queue()
    second = t.one.little(w.describe())
    th = threading.Thread(target=t.one.think, args=("Goal: read it\n" + (second or w.describe()), lines), daemon=True); th.start(); time.sleep(.05)
    t.one.lose() if hasattr(t.one, "lose") else setattr(t.one, "shown", None)          # the old one breaks off now
    t.one.busy.release(); th.join(5)
    check("nor one that breaks off while the next one waits", second and "Style 30" in last(t.seen[-1][0]), last(t.seen[-1][0])[:300])


def adding():
    real, page.text_in = page.text_in, lambda *a: ""        # nothing real is opened here: an empty field is empty
    w = Note("milk\neggs"); t = Talk(w); r = t.ask("add bread and tea", [put("bread\ntea", add=True), done("bread")])
    check("add writes after what is there", w.now == "milk\neggs\nbread\ntea", w.now)
    t.one.past.done and t.one.take_back(); check("and undo takes only that out again", w.now == "milk\neggs", w.now)
    w = Note(""); t = Talk(w); t.ask("add bread", [put("bread", add=True), done("bread")]); check("into an empty one as well", w.now == "bread", w.now)
    w = Note("a\r\nb"); t = Talk(w); t.ask("add c", [put("c\nd", add=True), done("c")]); check("with the line ends that it has", w.now == "a\r\nb\r\nc\r\nd", w.now)

    w = Note("milk\neggs"); t = Talk(w); read = w.read      # the driver says the same about a field that it cannot read as about an empty one
    def silent(): read(); w.rows[w.box].pop("value"); return w
    w.read = silent; page.text_in = lambda *a: None; r = t.ask("add bread", [put("bread", add=True), done("bread")], fail)
    check("a field that cannot be read is not taken for an empty one", w.now == "milk\neggs" and r.status == "fail" and "cannot be read" in last(t.seen[1][0]), (w.now, r.status))
    page.text_in = lambda *a: "milk\neggs"; t = Talk(w); t.ask("add bread", [put("bread", add=True), done("bread")]); check("and if Windows itself can read it, nothing is lost", w.now == "milk\neggs\nbread", w.now); page.text_in = lambda *a: ""

    w = Note("milk"); t = Talk(w); w.read(); w.now = "milk, and what he typed since"; t.one.window, t.one.spoken = w, "add bread"
    try: t.one.act(put("bread", add=True), w)
    except pilot.Stop as e: w.now += f" | {e}"
    check("and keeps what he typed in the meantime", w.now == "milk, and what he typed since bread", w.now)
    page.text_in = real


def rich():
    said = dict(ok=True, ms=1, image=None, text="", data=dict(snapshot_id="s", elements=[dict(element_index=0, role="Document", label="Text", value="a\rb\r\r")]))
    w = pilot.Window(Fake(call=lambda *a, **k: json.loads(json.dumps(said))), 1, 7); real, pilot.native.options = pilot.native.options, lambda *a: {}
    try: w.read()
    finally: pilot.native.options = real
    check("the line end that a rich text box adds is not his", w.rows[0]["value"] == "a\rb\r", w.rows)

    for was, role in (("a\rb", "Document"), ("a\r\nb", "Edit"), ("a\nb", "Edit")):       # in capitals its line ends came back as a visible "\\R"
        w = Note(was); w.role = role; t = Talk(w); r = t.ask("write c and d instead", [put("c\nd"), dict(do="done", expect=[dict(id=3, value="c\nd")], say="ok")])
        check(f"the model sees one kind of line end, and the field keeps its own ({was!r})", knows(t.seen[0][0], "a\nb") and w.now == was.replace("a", "c").replace("b", "d") and r.status == "done", (w.now, r.status, last(t.seen[0][0])[-90:]))


def long_text():
    many = "\n".join(f"line {n} is about the garden" for n in range(120)); w = Note(many); t = Talk(w); t.ask("swap two lines", fail)
    check("a page of text is shown whole", knows(*t.seen[0]), last(t.seen[0][0])[-200:])
    book = "\n".join(f"line {n} is about the garden and the sea" for n in range(1500)); half = book[:9000].upper()
    for role in ("Edit", "Document"):
        w = Note(book); w.role = role; t = Talk(w); r = t.ask("make it capitals", [put(half), done("LINE 1 ")], fail)
        check(f"a text too long to show says so ({role})", "characters" in str(line.findall(last(t.seen[0][0]))) and str(len(book)) in last(t.seen[0][0]), last(t.seen[0][0])[-200:])
        check(f"and half of it is never written over all of it ({role})", w.now == book and r.status == "fail" and "characters" in last(t.seen[1][0]), (len(w.now), r.status))
    w = Note(book); t = Talk(w); t.ask("add the end", [put("the end", add=True), done("the end")]); check("adding to it works", w.now == book + "\nthe end", w.now[-60:])
    w = Note(book); t = Talk(w); t.ask("clear all of it", [put(""), dict(do="done", expect=[dict(id=3, value="")], say="ok")]); check("clearing it works", w.now == "", len(w.now))
    t.one.take_back(); check("and undo brings all of it back", w.now == book, len(w.now))
    w = Note(book); t = Talk(w); t.ask("replace all of it with see you tomorrow", [put("See you tomorrow."), done("See you")]); check("so does putting his own words there instead", w.now == "See you tomorrow.", len(w.now))
    row = dict(id=5, role="Edit", label="Text", value=book, plain=False, enabled=True, is_password=False, focused=False, selected=None, hint="", web=True, el=None, at=(0, 0, 9, 9))
    web = page.Page.__new__(page.Page); pilot.Window.__init__(web, None, 1, 8)
    web.body, web.rows, web.options, web.tabs, web.url, web.title, web.labels, web.text = [row], {5: row}, {}, [], "https://a.example/", "A", [], book; web.read = lambda: web; wrote = []
    web.set, web.add, web.value_of = lambda r, v: wrote.append(v), lambda r, v: wrote.append("+" + v), lambda r: book
    t.one.spoken, t.one.last, t.one.presses = "make it capitals", None, []; out = []
    for step in (put(half, 5), put("the end", 5, add=True)):
        try: t.one.act(step, web)
        except pilot.Stop as e: out.append(str(e))
    check("the same on a page", str(len(book)) in web.describe() and wrote == ["+the end"] and len(out) == 1 and "characters" in out[0], (out, [x[:40] for x in wrote], web.describe()[-90:]))


if __name__ == "__main__":
    for f in (in_a_row, another, forgotten, adding, rich, long_text):
        try: f()
        except Exception as e: check(f.__name__, False, repr(e))
    print(f"{sum(good)}/{len(good)}"); sys.exit(not all(good))
