"""A large window is told once and after that only what changed in it. The brain must never get a wrong picture that way:
what it was told, put together, has to be the window as it is.

    python lab/diffs_test.py                         no model, no window, no sound
    python lab/aside.py lab/diffs_test.py page       the same with real pages in a browser of its own
"""
import functools, io, json, os, random, re, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "lab")]; sys.stdout.reconfigure(encoding="utf-8")
import brain, pilot, sent
good = []
def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


def put(before, told):
    """The old window with the changes put into it by somebody who knows nothing but what the first line says."""
    old = pilot.listing(before); lines = told.split("\n")[1:]; out = []; at = 0
    if not lines: return old
    def number(x): return (re.match(r'\[\d+\]|\{"(?:id|window)":\d+', x) or [None])[0]
    hunks, last = [], "+"
    for x in lines:
        if x[0] == " " and last != " ": hunks.append([])
        hunks[-1].append(x); last = x[0]
    for h in hunks:
        stay, gone, new = [[x[2:].removesuffix(" (moved)") for x in h if x[0] == s] for s in " -+"]
        taken = {number(x) for x in new} - {None}
        def fits(i):
            if old[i:i + len(stay)] != stay: return None
            j, left = i + len(stay), gone[:]
            while j < len(old):
                if left and pilot.gist(old[j]) == left[0]: left.pop(0)
                elif number(old[j]) not in taken: break
                j += 1
            return j if not left else None
        spots = [(i, j) for i in range(len(old)) if (j := fits(i)) is not None]
        assert len(spots) == 1, ("the place is not certain", len(spots), h[:6])
        i, j = spots[0]; assert i >= at, "from top to bottom"
        out += old[at:i + len(stay)] + new; at = j
    return out + old[at:]


# ---- exactly what changed ------------------------------------------------------
rnd = random.Random(11); WORDS = "amber river stone 0 0 0 red 1 quiet market seven paper cloud".split()
text = lambda: json.dumps(" ".join(rnd.choice(WORDS) for _ in range(rnd.choice((1, 1, 2, 6)))))
def some(n):
    ids = rnd.sample(range(1, 9999), n); page = rnd.random() < .5
    if page: return ["Window: \"Shop\"", "Address: \"http://x\"", "Visible part, top to bottom:"] + [text() if rnd.random() < .5 else f"[{i}] {rnd.choice(('button', 'hyperlink'))} {text()}" for i in ids]
    rows = [json.dumps(dict(id=i, role="Button", name=json.loads(text())), separators=(",", ":")) for i in ids[:n // 2]]
    return ["Window: \"Desk\"", "Controls:"] + rows + ["Other text: " + json.dumps([json.loads(text()) for _ in ids[n // 2:]]), "Open windows:"] + [json.dumps(dict(window=i, app="a.exe", title=json.loads(text())), separators=(",", ":")) for i in range(1, 6)]
def alter(lines):
    out = lines[:]
    for _ in range(rnd.choice((1, 1, 2, 5))):
        i, do = rnd.randrange(3, len(out)), rnd.randrange(6); numbered = re.match(r"(\[\d+\] \w+ )", out[i])
        if do == 0: del out[i]
        elif do == 1: out.insert(i, f"[{rnd.randrange(10000, 99999)}] button {text()}" if out[0] == 'Window: "Shop"' and rnd.random() < .5 else text())
        elif do == 2 and numbered: out[i] = numbered[1] + text()
        elif do == 3: j = rnd.randrange(3, len(out)); out[i], out[j] = out[j], out[i]
        elif do == 4: out.insert(rnd.randrange(3, len(out)), out.pop(i))
        elif do == 5 and out[i].startswith("Other text"): words = json.loads(out[i][12:]); words[rnd.randrange(len(words))] = "Saved"; out[i] = "Other text: " + json.dumps(words)
    return out
wrong, told_, whole, size, was = [], 0, 0, 0, 0
for n in range(4000):
    a = some(rnd.choice((12, 40, 150))); b = alter(a); before, now = "\n".join(a), "\n".join(b); told = pilot.changes(before, now)
    if told is None: whole += 1; continue
    told_ += 1; size += len(told); was += len(now)
    try: ok = put(before, told) == pilot.listing(now)
    except AssertionError as e: ok = False; told = e.args
    if not ok: wrong.append((told, now[:200]))
check(f"4000 changed windows: {told_} told as changes give exactly the window again, {whole} were told whole", not wrong and told_ > 2400, (len(wrong), told_, wrong[:1]))
rows = ['Window: "x"', 'Address: "http://a/1"'] + [f'[{i}] hyperlink "Lamp {i}"' for i in range(40)]; J = "\n".join
check("a list that was sorted the other way is not the same window", pilot.changes(J(rows), J(rows[:2] + rows[:1:-1])) is None)
swap = rows[:]; swap[9], swap[10] = swap[10], swap[9]; check("nor is one with two rows in another order", "Lamp 7" in (pilot.changes(J(rows), J(swap)) or "Lamp 7") and "as described before." not in (pilot.changes(J(rows), J(swap)) or ""))
few = rows + ['"0"', '"red"', '"0"']; check("one of two equal words went: that is told", '- "0"' in pilot.changes(J(few), J(few[:-1])), pilot.changes(J(few), J(few[:-1])))
up = rows[:2] + [rows[30]] + rows[2:30] + rows[31:]; told = pilot.changes(J(rows), J(up)); check("what went to another place is not told as gone", told.count("[28]") == 2 and "- [28] (moved)" in told and "(moved)" not in pilot.changes(J(few), J(few[:-1])), told)
new = rows[:]; new.insert(12, '"Sold out"'); check("a new word comes with its place", '  [9] hyperlink "Lamp 9"\n+ "Sold out"' in pilot.changes(J(rows), J(new)), pilot.changes(J(rows), J(new)))
check("another address is another page", pilot.changes(J(rows), J([rows[0], 'Address: "http://a/2"'] + rows[2:])) is None)
long = 'Window: "x"\nOther text: ' + json.dumps([f"word {i}" for i in range(400)] + ["Ready"]); told = pilot.changes(long, long.replace("Ready", "Saved")); check("one word in a long line of them does not bring the whole line again", told and len(told) < 400 and "Saved" in told, told)
slow = []
for kind in (lambda i: f'"{i % 7}"', lambda i: f'[{i}] button "Open {i}"', lambda i: '"0"'):
    a = ['Window: "x"'] + [kind(i) for i in range(2000)]; b = a[:]; b[5:5] = ['"new"']; b[1500] = '"other"'; del b[900:903]; t = time.perf_counter(); pilot.changes(J(a), J(b)); slow.append(round(1000 * (time.perf_counter() - t), 1))
check(f"2000 lines are compared in {slow} ms", max(slow) < 400, slow)


# ---- through the planner ---------------------------------------------------------
class Brain:
    """Answers at once, or when it is let go, and writes down what it was asked."""
    long, name, slow, asking, dropped, ahead = 10 ** 9, "b", False, False, False, True
    def __init__(self, say): self.say, self.log, self.go, self.cut = say, [], threading.Event(), []; self.go.set()
    def ask(self, text, on_text=None, picture=None):
        self.asking, self.dropped = True, False; self.log.append(text)
        while not self.go.wait(.01) and not self.dropped: pass
        if self.dropped: self.cut.append(text)
        else: on_text(self.say(text))
        self.asking = False; return dict(final="", text="")
    def drop(self): self.dropped = self.asking; return True
    def gone(self): return False
class Big:
    at, title, app, rows, text = dict(window_id=1), "", "x.exe", {}, ""
    def __init__(self, n=300): self.lines = ['Window: "Shop"', 'Address: "http://x"'] + [f'[{i}] hyperlink "A long name for thing number {i}"' for i in range(n)]
    def read(self): return self
    def describe(self): return "\n".join(self.lines)
class Knows:
    """What the brain knows of the window by now, from nothing but what it was told."""
    def __init__(self): self.text = ""
    def hears(self, prompt):
        if 'Window: "Shop"' in prompt: self.text = prompt[prompt.index('Window: "Shop"'):]; self.text = "\n".join(x for x in self.text.split("\n") if re.match(r'Window: "|Address|\[\d', x)); return "whole"
        at = prompt.find("The window is as described before"); lines = prompt[at:].split("\n"); n = next((i for i, x in enumerate(lines) if i and x[:2] not in ("  ", "+ ", "- ")), len(lines))
        self.text = "\n".join(put(self.text, "\n".join(lines[:n]))) if n > 1 else self.text; return "changes" if n > 1 else "same"
desk = Fake(describe=lambda w: "", current=lambda: None)
def planner(say, window=None):
    w, b = window or Big(), Brain(say); l = pilot.TerpPilot(Fake(call=lambda *a, **k: dict(ok=True, data={}, image=None)), b, lambda *a: False); l.act = lambda step, w, *_: None; l.reflex = lambda *a, **k: None; l.pointed = lambda g: ""; return l, w, b
answers = lambda text: '{"do":"answer","say":"ok"}\n'
l, w, b = planner(answers); knows, kinds = Knows(), []
for i in range(14):
    if i not in (3,): w.lines[20 + i] = f'[{18 + i}] hyperlink "Changed {i}"'
    l.run(f"thing {i}", w, 4, desk); kinds.append(knows.hears(b.log[-1]))
    if knows.text != w.describe(): kinds.append("WRONG")
check("a second request in a large window brings only the changes, eight times at most, and always gives the right window", kinds == ["whole"] + ["changes"] * 2 + ["same"] + ["changes"] * 6 + ["whole"] + ["changes"] * 3, kinds)
print("     characters:", len(b.log[0]), "whole,", len(b.log[1]), "with only the changes")
l, w, b = planner(answers, Big(20)); [l.run("thing", w, 4, desk) for _ in range(2)]; check("a small window goes whole each time", all("Window: " in x for x in b.log), b.log)
turns = ['{"do":"click","id":1}\n{"do":"look"}\n', '{"do":"click","id":2}\n{"do":"look"}\n', '{"do":"nonsense"}\n', '{"do":"answer","say":"ok"}\n']
l, w, b = planner(lambda text: turns[len(b.log) - 1]); act = l.act; l.act = lambda step, *_: w.lines.__setitem__(5 + step["id"], f'[{3 + step["id"]}] hyperlink "Pressed"')
l.run("press them", w, 6, desk); knows = Knows(); kinds = [knows.hears(x) for x in b.log]
check("within one request as well, and after a problem it gets the whole window", kinds == ["whole", "changes", "changes", "whole"] and "Problem" in b.log[3] and knows.text == w.describe(), kinds)
l, w, b = planner(answers); l.run("one", w, 4, desk); l.gone = lambda: True; w.lines[30] = '[28] hyperlink "Came meanwhile"'; l.run("two", w, 4, desk); l.gone = lambda: False; l.run("three", w, 4, desk)
check("what a stopped request never told the brain is told by the next one", len(b.log) == 2 and "Came meanwhile" in b.log[1], b.log[1][:300])
l, w, b = planner(answers); l.run("one", w, 4, desk); l.brain = Brain(answers); l.run("two", w, 4, desk); check("a new brain gets the whole window", "Window: " in l.brain.log[0], l.brain.log)
l, w, b = planner(answers); b.drop = lambda: False; l.run("one", w, 4, desk); l.drop(); l.run("two", w, 4, desk); check("and one whose conversation loses what is given up", "Window: " in b.log[1], b.log[1][:200])
def broken(*a, **k): b.log.append(a[0]); raise RuntimeError("no")
l, w, b = planner(answers); l.run("one", w, 4, desk); real = b.ask; b.ask = broken; l.run("two", w, 4, desk); b.ask = real; l.run("three", w, 4, desk); check("and after a question that broke off", "Window: " in b.log[-1], b.log[-1][:200])

def summed():
    """Claude Code sums up a very long talk by itself, and says so with this event."""
    ev = lambda **e: dict(type="stream_event", event=e); told = [dict(type="system", subtype="init"), dict(type="system", subtype="compact_boundary", compact_metadata=dict(trigger="auto")), ev(type="message_start"), ev(type="content_block_delta", delta=dict(type="text_delta", text="ok")), ev(type="message_delta", delta=dict(stop_reason="end_turn")), ev(type="message_stop")]
    b = brain.ClaudeBrain.__new__(brain.ClaudeBrain); b.asked, b.err, b.door, b.stops, b.stopped = True, [], threading.Lock(), 0, 0; b.p = Fake(stdin=io.BytesIO(), stdout=Fake(readline=lambda: json.dumps(told.pop(0)).encode() + b"\n")); return b.ask("hi")["text"], b.cut
check("when Claude Code sums up the talk by itself, that counts as forgotten", summed() == ("ok", 1), summed())
l, w, b = planner(answers); l.run("one", w, 4, desk); b.cut = 1; l.run("two", w, 4, desk); check("and then the whole window goes again", "Window: " in b.log[1], b.log[1][:200])
class Little(brain.OpenBrain):
    """A model at home with room for two of these windows. What it is asked goes nowhere; it is written down what it still knew by then."""
    def read(self, t): self.knew.append(([m["content"] for m in self.talk if m["role"] == "user"], self.w.describe())); t.add('{"do":"answer","say":"%s"}\n' % ("ok " * self.wordy))
l, w, b = planner(answers, Big(50)); l.brain = b = Little("m", "r", context=2000, client=Fake()); b.knew, b.w, b.wordy = [], w, 1
b.ask("old " * 1100); l.run("one", w, 4, desk); w.lines[8] = '[6] hyperlink "Changed"'; l.run("two", w, 4, desk)
known = Knows(); kinds = [known.hears(x) for x in b.knew[-1][0]]
check("forgetting only an older question leaves the window there for the changes", b.cut == 1 and kinds == ["whole", "changes"] and known.text == w.describe(), (b.cut, kinds))
b.ask("talk " * 200); l.run("three " * 450, w, 4, desk)
check("forgetting the window itself brings it all back", b.cut > 1 and w.describe() in b.knew[-1][0][-1], b.cut)
def forgets(context, size=300, then=0, asks=2500, talk=0, wordy=1, times=12):
    """What it still knew at each question, put together again, is the window as it was. Gives where it was not, and how often the changes were enough."""
    l, w, b = planner(answers, Big(size)); l.brain = b = Little("m", "r", "http://127.0.0.1:9/v1", context=context, client=Fake()); b.knew, b.w, b.wordy = [], w, wordy
    for i in range(times):
        if then and i == 1: del w.lines[then:]
        w.lines[20 + i] = f'[{18 + i}] hyperlink "Changed {i}"'; l.run(f"thing {i} " + "and so on " * (asks // 10), w, 4, desk, ["Terp: " + "blah " * (talk // 5)] if talk else ())
    lost = []
    for i, (knew, window) in enumerate(b.knew):
        k = Knows(); [k.hears(x[x.rindex('Window: "Shop"'):] if 'Window: "Shop"' in x else x) for x in knew if k.text or 'Window: "Shop"' in x]
        if k.text != window: lost.append(i)
    return lost, sum('Window: "Shop"' not in knew[-1] for knew, _ in b.knew), b.cut
for name, how in (("a model with little room", dict(context=13000)), ("  also when much was said before", dict(context=10240, talk=7000)), ("  when the window was larger once and he talks a lot", dict(context=13000, size=560, then=170, asks=9000, wordy=400)), ("  with long answers", dict(context=13000, wordy=700)), ("  with hardly any room", dict(context=6000))):
    lost, few, cut = forgets(**how); check(f"{name} is never told only the changes of a window it had to forget; {few} of 12 times they were enough", not lost and cut, (lost, few, cut))
for C in (brain.ClaudeBrain, brain.CodexBrain, brain.AnthropicBrain):          # these forget nothing by themselves, or say so, and count their questions in ways of their own
    l, w, b = planner(answers); l.brain = b = type(C.__name__, (Brain, C), {})(answers); b.number = 3; said = [l.run(f"thing {i}", w, 4, desk)["status"] for i in range(3)]
    check(f"a planner like {C.__name__} gets the window once, and after that what changed", said == ["answer"] * 3 and ["Window: " in x for x in b.log] == [True, False, False], (said, [x[:80] for x in b.log]))
l, w, b = planner(answers); b.long = 100000; l.run("one", w, 4, desk); l.run("two", w, 4, desk); l.sent += 140000; l.shown = l.shown[:2] + (l.sent,) + l.shown[3:]; l.run("three", w, 4, desk); check("as it does when the talk is so long that this is near", ["Window: " in x for x in b.log] == [True, False, True], [x[:100] for x in b.log])

# ---- the page "Last request" ------------------------------------------------------
line = '+ {"window":3,"app":"chrome.exe","title":"Private thing"}'
check("there a changed line is read like any other", sent.listed(line)["title"] == "Private thing" and sent.readable(line) == ["+ 3: chrome.exe, Private thing"] and sent.controls('  [4] button "Go"\n+ {"id":5,"role":"Edit","name":"To"}\n- {"id":6}') == {4: ("button", "Go"), 5: ("edit", "To")}, (sent.readable(line), sent.controls('  [4] button "Go"')))

b = sent.Book(); b.seen = lambda: ({}, {3: 77}); b.veiled[77] = True; what = dict(use="local", model="m", to="", role="plan", rules=1)
def asked(goal, text, answer): b.begin(goal); c = b.ask(what, text, None, 0); c.out.append(answer); c.end = time.perf_counter(); b.over(goal, "answer", "", 5); return json.dumps(b.view())
asked("one", 'Window: "Shop"\n[12] button "Go"\nOpen windows:\n' + line[2:], '{"do":"look"}'); v = asked("two", "The window is as described before.", '{"do":"click","id":12}\n{"do":"answer","say":"Private thing is open"}')
check("what was told in the request before: the control has its name, the title of a private window is still hidden", "Private thing" not in v and 'Click button \\"Go\\"' in v, v)

# ---- real pages --------------------------------------------------------------------
def pages():
    import fresh_test as ft, lab_chrome as lc, page
    from hands import Hands; from desktop import Desktop
    server = ft.Server(("127.0.0.1", 0), functools.partial(ft.quiet, directory=str(ROOT / "lab"))); threading.Thread(target=server.serve_forever, daemon=True).start()
    h = Hands("diffslab"); h.call("set_agent_cursor_enabled", enabled=False); d = None
    try:
        pid, hwnd = lc.reuse(h, f"http://127.0.0.1:{server.server_port}/big.html?kind=list&n=800"); time.sleep(1.5); tab = lc.Tab(lc.pages()[0]["webSocketDebuggerUrl"])
        l, _, b = planner(answers); w = page.Page(None, pid, hwnd); before = w.read().describe(); count = dict(told=0, whole=0)
        for name, js in ft.CHANGES.items():
            tab.js(js + ";0"); time.sleep(.5); now = page.Page(None, pid, hwnd).read().describe(); told = pilot.changes(before, now)
            ok = told is None or put(before, told) == pilot.listing(now); count["told" if told else "whole"] += 1
            check(f"{name}: " + ("the whole page again" if not told else f"{len(told)} characters instead of {len(now)}"), ok and before != now, "nothing changed" if before == now else told); before = now
        # the whole way: two requests on one long page, and the page changes between them
        tab.close(); lc.reuse(h, f"http://127.0.0.1:{server.server_port}/big.html?kind=article&n=2000"); tab = lc.Tab(lc.pages()[0]["webSocketDebuggerUrl"])
        tab.js("document.body.style.fontSize='6px';window.hits=[];var g=document.querySelector('nav button');g.onclick=()=>hits.push('go');0"); time.sleep(1.5); known = Knows()
        def click(text):
            known.hears(text.replace('Window: "Big article 2000', 'Window: "Shop"\n"Big article 2000')); m = re.search(r'\[(\d+)\] button "%s"' % ("New one" if "New one" in text else "Go"), known.text)
            return json.dumps(dict(do="click", id=int(m[1]))) + '\n{"do":"answer","say":"ok"}\n'
        b = Brain(click); l = pilot.TerpPilot(h, b, lambda *a: False); d = Desktop(h, only={pid}); d.front, d.front_of, d.apps = hwnd, lambda x: d.at(x), {}
        l.run("press the Go thing", d.current(), 8, d, []); tab.js("window.b2=document.createElement('button');b2.textContent='New one';b2.onclick=()=>hits.push('new');g.after(b2);0"); time.sleep(1.5); r = l.run("press the New one thing", d.current(), 8, d, [])
        time.sleep(.3); check("the second request brings only the new button, and that is the one it presses", tab.js("hits.join()") == "go,new" and len(b.log) == 2 and len(b.log[1]) < .2 * len(b.log[0]), (tab.js("hits.join()"), r, b.log[-1][:500]))
        print("     characters:", [len(x) for x in b.log]); tab.close()
    finally:
        if d: d.watching = False
        lc.stop(); h.close()


if "page" in sys.argv: pages()
print(f"{sum(good)}/{len(good)}", flush=True); os._exit(not all(good))
