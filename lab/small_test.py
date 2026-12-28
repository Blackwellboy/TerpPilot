"""Models that run at home: the form of an answer, steps that are almost right, and the second look before a step runs.

    python lab/small_test.py                          the rules, against a pretend server. No window
    python lab/aside.py lab/small_test.py desk        what a 12B model really did wrong on 2026-12-22, done again in the practice program: without the second look, then with it
"""
import json, re, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace as Fake
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]; sys.stdout.reconfigure(encoding="utf-8")
import brain, pilot, parts, small
from steps import Flow, Steps
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:500], flush=True)


# ---- a server that pretends ------------------------------------------------
class Server(BaseHTTPRequestHandler):
    """obeys: keeps to the form. thinks: thinks first. robbed: the form takes the thinking away. status: refuses the form."""
    how, got = {}, []

    def log_message(self, *_): pass

    def handle(self):
        try: super().handle()
        except ConnectionError: pass            # it had heard enough, and that is meant to be so

    def out(self, d, status=200):
        d = json.dumps(d).encode(); self.send_response(status); self.send_header("Content-Length", str(len(d))); self.end_headers(); self.wfile.write(d)

    def do_GET(self):
        self.out(dict(data=[dict(id="m", meta=dict(n_params=self.how["llama"]))])) if self.how.get("llama") else self.out(dict(data=[dict(id="m")]))

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/api/show":
            return self.out(dict(model_info={"general.parameter_count": self.how["ollama"]})) if self.how.get("ollama") else self.out({}, 404)
        self.got.append(body); form = "response_format" in body
        if form and self.how.get("status"):
            return self.out(dict(error=dict(message="unknown field")), self.how["status"])
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.send_header("Connection", "close"); self.end_headers(); self.close_connection = True
        put = lambda **d: self.wfile.write(b"data: " + json.dumps(dict(id="1", object="chat.completion.chunk", created=1, model="m", choices=[dict(index=0, delta=d, finish_reason=None)])).encode() + b"\n\n")
        if self.how.get("thinks") and not (form and self.how.get("robbed")):
            if self.how["thinks"] == "apart": put(reasoning_content="Hm. ")
            elif self.how["thinks"] == "structured": put(reasoning=[dict(text="private")])
            elif self.how["thinks"] == "empty": put(content="<think>\n"); put(content="</think>")
            else: put(content="<think>Hm.</think>")
        for piece in ('[{"do":"as', 'k","say":"Hi."}', "]") if form and self.how.get("obeys") else ('{"do":"ask","say":"Hi."}',) if self.how.get("tidy") else ("Hel", "lo."):
            put(content=piece)
        self.wfile.write(b"data: [DONE]\n\n")


def servers():
    s = ThreadingHTTPServer(("127.0.0.1", 0), Server); threading.Thread(target=s.serve_forever, daemon=True).start()
    at = f"http://127.0.0.1:{s.server_port}/v1"

    def made(effort="", model="m", system=pilot.SYSTEM, **how):
        small.KNOWN.clear(); small.FORM.clear(); Server.got.clear(); Server.how = how
        p = Path(tempfile.mkdtemp()) / "setup.toml"; p.write_text(f'[brain]\nuse="local"\nmodel="{model}"\naddress="{at}"\n' + (f'effort="{effort}"\n' if effort else "") + how.get("more", ""), "utf-8")
        s = parts.read(p); b = brain.make("brain", system, setup=s); b.setup = s["brain"]; return b

    def talks(b):
        """Two jobs, one after the other, through the planner."""
        l = pilot.TerpPilot(None, b, lambda *a: False); w = Fake(at=dict(window_id=1), read=lambda: None, rows={}, text="", describe=lambda: "A window.", title="", known=lambda: [])
        return [l.run("say hi", w, 2) for _ in range(2)]
    forms = lambda: ["response_format" in b for b in Server.got]
    b = made(effort="none", tidy=True); talks(b); check("a model that writes steps is never held to a form", forms() == [False] * 2 and b.form is None, forms())
    for thinks, effort, want in (("apart", "none", True), ("structured", "none", True), ("inside", "none", True), ("empty", "none", False), ("inside", "low", False), (None, "none", False)):
        b = made(system=pilot.SYSTEM + pilot.DESK, effort=effort, thinks=thinks, tidy=True, obeys=True, robbed=True, llama=12e9)
        b.warm('Warm up. Reply with {"do":"look"} only.'); talks(b)
        check(f"thinking at warm-up ({thinks}, effort {effort}): a form from the first request only if told not to think", forms() == [False, want, want] and (not want or Server.got[1]["response_format"]["json_schema"]["strict"]), forms())
    b = made(system=pilot.SYSTEM + pilot.DESK, effort="none", thinks="inside", tidy=True, status=400, llama=12e9); b.warm("Warm up."); talks(b)
    check("a server that refuses that form is not asked for it again", forms() == [False, True, False, False], forms())
    for name, want, how in [("the server can", [False, True, True], dict(effort="none", obeys=True)), ("it takes no notice of it", [False, True, False, False], dict(effort="none")),
                            ("it does not know it, and is asked again without", [False, True, False, False, False], dict(effort="none", status=400)), ("it thinks first, and still does", [False, True, True], dict(obeys=True, thinks="apart")),
                            ("the same with its thoughts in the answer", [False, True, True], dict(obeys=True, thinks="inside")), ("the form takes its thinking away", [False, True, False, False], dict(obeys=True, thinks="apart", robbed=True))]:
        b = made(**how, llama=12e9); r = talks(b); check(f"an answer that cannot be read, and then: {name}", forms() == want and bool(b.form) == (want[-1] is True), (forms(), [x["status"] for x in r]))
        Server.got.clear(); b2 = brain.make("brain", pilot.SYSTEM, setup=dict(brain=b.setup)); check("        a new conversation knows that already", bool(b2.form) == bool(b.form), b2.form)
    b = made(effort="none", status=500, llama=12e9); r = talks(b); check("some servers say 500 to a form they cannot use (the client itself tries that twice)", forms() == [False, True, True, False, False, False] and "error" not in [x["status"] for x in r], (forms(), r))
    b = made(effort="none", obeys=True, llama=27e9); talks(b); check("a large model is only held to its next answer: it writes slower that way", forms() == [False, True, False, True] and b.form is None, forms())
    b = made(effort="none", obeys=True); b.slipped(); steps = Steps(); got = []; b.ask("Goal", lambda t: got.extend(steps.add(t)))
    check("a step runs before the list it stands in is over", got == [dict(do="ask", say="Hi.")], got)
    b = brain.make("brain", "You answer in one word.", setup=dict(brain=b.setup)); b.slipped(); check("no other part of the program is held to a form", b.form is None)
    for name, want, how in [("llama.cpp says 12B", True, dict(llama=12.2e9)), ("llama.cpp says 27B", False, dict(llama=27.3e9)), ("Ollama says 8B", True, dict(ollama=8.0e9)), ("the name says 4B", True, dict(model="gemma4:e4b-it-q4")),
                            ("the name says 27B", False, dict(model="qwen3.8-27b-q4_k_m")), ("nobody knows", False, dict(model="phi-next")), ("he wants the short ones", True, dict(llama=27.3e9, more='rules="short"\n')), ("he wants the long ones", False, dict(llama=4e9, more='rules="full"\n'))]:
        b = made(effort="none", **how)
        check(f"short rules: {name}", b.rules.startswith(small.RULES) == want and b.talk[0]["content"] == b.rules, b.rules[:80])
    small.KNOWN.clear(); Server.how = dict(llama=12e9); check("llama.cpp runs one model, whatever it is called in the setup", small.size(at, "mine") == 12, small.KNOWN)
    s.shutdown(); s.server_close(); small.KNOWN.clear(); check("a server that is not up yet is asked again later", small.size(at, "some-8b") == 8 and not small.KNOWN, small.KNOWN)


def instructions():
    import host, importlib, parts
    from inspect import cleandoc
    mods = {n: importlib.import_module(n) for n in host.ADDONS}
    full = pilot.SYSTEM + pilot.DESK + "".join("\n\n" + cleandoc(getattr(m, host.ADDONS[n]).PROMPT) for n, m in mods.items())
    full += "\n\nWhich step fits:\n" + "\n".join("- " + line for need, line in host.FITS if all(n in mods for n in need.split())) + "\n\nYOU ARE A GUEST. Never do more than the guest may."
    sent = host.instructions({n: getattr(m, host.ADDONS[n]) for n, m in mods.items()}, parts.read(said=dict(brain=dict(use="local", address="http://127.0.0.1:9/v1", model="some-8b")))) + "\n\nYOU ARE A GUEST. Never do more than the guest may."       # what the app sends; full is every ability in all its words
    m = dict(rules="short", address="x", model="y"); short = small.rules(sent, m)
    from steps import wording
    print(f"  rules: {len(wording(full, False)):,} letters in full, {len(short):,} short")
    check("the short rules are less than half as long", len(short) < .5 * len(wording(full, False)), len(short))
    check("what is not known word for word stays", short.endswith("\n\nYOU ARE A GUEST. Never do more than the guest may."), short[-200:])
    check("nothing is left of the long ones", not [n for n, m in mods.items() if getattr(a := getattr(m, host.ADDONS[n]), "SHORT", "") and cleandoc(a.PROMPT) in short] and "Which step fits" not in short and "\u27e6" not in short, short[:200])
    check("a password or a yes is still never passed on", "Never pass on a yes" in short)
    bad = []
    for text in (small.RULES, small.DESK, *small.LINES.values(), *(getattr(a := getattr(m, host.ADDONS[n]), "SHORT", "") or a.PROMPT for n, m in mods.items())):
        for line in text.splitlines():
            s = Steps()
            for step in s.add("\n".join(re.findall(r'\{"do".*?\}(?=\s|$|\.|,)', line)) + "\n") + s.end():
                if str(step.get("do")).startswith("unreadable"): bad.append(line)
    check("every example in the short rules can be read", not bad, bad)
    do = lambda text: {n for x in small.schema(text)["items"]["anyOf"] for n in (x["properties"]["do"].get("enum") or [x["properties"]["do"]["const"]])}
    check("the form knows every step of the full rules", do(wording(full, False)) >= {"click", "set", "done", "think", "tab", "pc", "timer", "draw", "sys", "agent", "habit", "guide"}, do(wording(full, False)))
    check("and of the short ones", do(short) >= {"click", "set", "done", "think", "tab", "pc", "timer", "draw", "sys", "agent", "habit", "guide"}, do(short))
    check("a step that these rules do not know is not in it", not do(pilot.wording and small.RULES) & {"tab", "pc", "draw"}, do(small.RULES))
    names = lambda text: next(x["required"] for x in small.schema(text)["items"]["anyOf"] if x["properties"]["do"].get("const") == "click")
    check("only a small model has to name what it presses", (names(short), names(wording(full, False))) == (["do", "name", "id"], ["do", "id"]))


def points():
    """The server constrains a whole answer, before Steps sees any of it."""
    from jsonschema import Draft202012Validator
    from steps import wording
    from unittest.mock import patch

    point = dict(do="point", target="the red tile")
    bare = dict(point, at=[412, 300])
    full = wording(pilot.SYSTEM + pilot.DESK, False)
    for name, rules in (("short", small.RULES), ("full", full)):
        b = Fake(name="canvas", where="local", plans=True, rules=rules, sees=True)
        with patch.dict(small.FORM, clear=True):
            brain.OpenBrain.slipped(b)
        payload = json.loads(json.dumps(dict(response_format=b.form)))
        form = payload["response_format"]["json_schema"]
        validator = Draft202012Validator(form["schema"])
        valid = [point, dict(point, id=12), bare, dict(point, at=[0, 1399.5])]
        invalid = [dict(point, at=a) for a in (None, "1,2", [], [1], [1, 2, 3], [True, 2], [1, "2"],
                                                [-1, 2], [1, 1400], [1, None], [[1], 2])]
        invalid += [dict(do="point", at=[1, 2]), dict(bare, target=""), dict(bare, target=7), dict(bare, id=12)]
        wrong = [s for s in valid if not validator.is_valid([s])] + [s for s in invalid if validator.is_valid([s])]
        check(f"{name} form accepts named points and exact pixel pairs only", form["strict"] and not wrong, wrong)
    stream = Steps()
    got = [small.tidy(step) for c in json.dumps([bare, dict(do="look")]) for step in stream.add(c)]
    got.extend(small.tidy(step) for step in stream.end())
    check("the point and its following look survive a streamed answer", got == [bare, dict(do="look")], got)


# ---- steps that are almost right -------------------------------------------
def nearly():
    for wrote, want in [
        ('{"action":"press","id":"5"}', dict(do="click", id=5)), ("{'do': 'set', 'id': 8, 'value': \"Ada's\", 'add': True,}", dict(do="set", id=8, value="Ada's", add=True)),
        ('{do: "click", id: 5}', dict(do="click", id=5)), ('{"name":"click","arguments":{"id":5}}', dict(do="click", id=5)), ('<tool_call>\n{"name": "set", "arguments": {"id": 8, "value": "x"}}\n</tool_call>', dict(do="set", id=8, value="x")),
        ('{"do":"type","id":8,"text":"Ada"}', dict(do="set", id=8, value="Ada")), ('{"do":"type","text":"Ada"}', dict(do="type", text="Ada")), ('{"do":"fill","id":8,"text":"Ada"}', dict(do="set", id=8, value="Ada")),
        ('{"do":"press","key":"Enter"}', dict(do="key", keys="Enter")), ('{"do":"key","keys":["Control","S"]}', dict(do="key", keys="ctrl+S")), ('{"do":"key","keys":"ctrl + enter"}', dict(do="key", keys="ctrl+enter")),
        ('{"do":"menu","path":"File > Export orders"}', dict(do="menu", path=["File", "Export orders"])), ('{"do":"done","expect":{"shows":"Ada"},"message":"ok"}', dict(do="done", expect=[dict(shows="Ada")], say="ok")),
        ('{"do":"done","expect":["Ada",{"id":"3","selected":true}],"say":"ok"}', dict(do="done", expect=[dict(shows="Ada"), dict(id=3, selected=True)], say="ok")), ('{"do":"finish","say":"ok"}', dict(do="done", say="ok")),
        ('{"do":"select","id":11,"value":"High"}', dict(do="set", id=11, value="High")), ('{"do":"select","id":3}', dict(do="click", id=3)), ('{"do":"set","id":8,"value":"a, id: 3 or {b}"}', dict(do="set", id=8, value="a, id: 3 or {b}")),
        ('{"do":"scroll","to":"release-notes"}', dict(do="scroll", to="release-notes")), ('{"do":"scroll","direction":"up"}', dict(do="scroll", way="up")), ("{'do':'set','id':8,'value':'note: true, id: 3'}", dict(do="set", id=8, value="note: true, id: 3"))]:
        for size in (1, 7, 1000):
            s = Steps(); got = [small.tidy(x) for i in range(0, len(wrote), size) for x in s.add(wrote[i:i + size])] + [small.tidy(x) for x in s.end()]
            if got != [want]: break
        check(f"almost right: {wrote[:58]!r}", got == [want], got)
    s = Steps(); wrote = 'set 5 "d = [\n{\'name\': 1},\n{do: 2}]\n' + "word " * 30 + '"\nclick 7\n'; got = [x for i in range(0, len(wrote), 9) for x in s.add(wrote[i:i + 9])] + s.end()
    check("code with braces in it, typed as it comes, is not cut off", len(got) == 2 and got[0]["value"].startswith("d = [\n{'name': 1},\n{do: 2}]\nword") and got[1] == dict(do="click", id=7), got)
    import steps as st
    whole_ = [dict(do="click", id=5), dict(do="set", id=8, value="x", add=True), dict(do="pc", act="volume", to=30), dict(do="think", needs="web"), dict(do="open", app="Spotify", say="ok"), dict(do="tab", window=2, id=3), dict(do="done", expect=[dict(id=8, value="7")], say="ok"), dict(do="habit", act="run", name="stream")]
    check("a step that is right stays as it is", [small.tidy(dict(x)) for x in whole_] == whole_)
    check("a step of an add-on is not taken for something else", small.tidy(dict(do="check", text="5"), lambda do: do == "check") == dict(do="check", text="5"))
    for nonsense in ('{"do": click the row}', '{"do":"banana","id":3}', '{"note":"click 5"}'):
        s = Steps(); got = [small.tidy(x) for x in s.add(nonsense + "\n") + s.end()]
        check(f"nonsense stays nonsense: {nonsense}", got and got[0].get("do") not in pilot.ACTIONS, got)
    s = Steps(); wrote = '{"do":"set","name":"No\\"tes","id":14,"value":"' + "word " * 30 + 'end"}\n'; got = [x for i in range(0, len(wrote), 5) for x in s.add(wrote[i:i + 5])]
    check("a long text with a name is still typed as it comes", len(got) == 1 and (got[0]["name"], got[0]["id"]) == ('No"tes', 14) and got[0]["value"] == "word " * 30 + "end" and st, got)


# ---- the second look -------------------------------------------------------
def rows(*what):
    return {i: dict(role=r, label=l, value=v, selected=None, enabled=True) for i, (r, l, v) in enumerate(what)}


L, E, B = "ListItem", "Edit", "Button"
ORDERS = [("MenuItem", "File", None), (L, "Maya Ortiz - Desk lamp x2 [Normal]", None), (L, "Theo Lindqvist - Monitor arm x1 [Normal]", None), (L, "Priya Nair - Standing mat x3 [Low]", None), (L, "Theo Lindqvist - Cable tray x4 [Normal]", None),
          (B, "New order", None), (B, "Duplicate", None), (B, "Delete order", None), (E, "Customer", ""), (E, "Item", ""), (E, "Quantity", ""), ("ComboBox", "Priority", ""), ("Text", "Customer", None), ("CheckBox", "Gift wrap", None), (E, "Notes", ""), (B, "Save order", None)]


class Win:
    """A window as the second look sees it. now: what the fields hold after a row was clicked, which the model has not seen yet."""
    hands, at, now = None, {}, {}

    def __init__(self, *_, **__):
        self.rows = rows(*ORDERS); self.text = "\n".join(x["label"] for x in self.rows.values())

    def read(self):
        for i, v in Win.now.items(): self.rows[i].update(v)
        return self

    def known(self): return []


class SimpleWin(Win):
    def __init__(self, *what): self.rows = rows(*what); self.text = "\n".join(x["label"] for x in self.rows.values())


def looked(goal, *steps, talk=(), now={}, window=None):
    """What becomes of these steps: each as it would run, or why it does not."""
    Win.now = now; w, out = window or Win(), []; g = small.Guard(lambda: goal, talk, pilot.Stop)
    for step in steps:
        step = dict(step)
        try: out.append(step if g.step(step, w) else "so already")
        except pilot.Stop as e: out.append("stop: " + str(e))
        except small.Which as e: out.append("ask: " + str(e)); break
    return out


click, put = lambda i, **k: dict(do="click", id=i, **k), lambda i, v, **k: dict(do="set", id=i, value=v, **k)


def first_save():
    for role in ("Button", "SplitButton", "MenuItem"):
        for want, has in (("Save", "Save As…"), ("Save As", "Save"), ("Save", "Save All"), ("Save All", "Save"), ("Save", "Don't save"), ("Save", "Sav"), ("Save As", "Save As..")):
            for step in (click(0), click(0, name=has)):
                got = looked("Click " + want, step, window=SimpleWin((role, has, None)))
                check(f"{role} {want} never substitutes {has} from {step}", str(got[0]).startswith("stop: "), got)
        for want, has in (("Save", "S&ave\tCtrl+S"), ("Save All", "Save &All"), ("Save As", "Save &As…\tCtrl+Shift+S")):
            got = looked(f'Press the "{want}" button.', click(0, name=want), window=SimpleWin((role, has, None)))
            check(f"the real caption for {want} on a {role}", got == [click(0, name=want)], got)
    win = SimpleWin((B, "Save As…", None), (B, "Save As…", None))
    win.rows[0]["help"], win.rows[1]["help"] = "Invoices", "Contracts"
    got = looked("Click Save As", click(0, name="Save As"), window=win)
    check("an unqualified first click cannot distinguish duplicate Save As buttons", str(got[0]).startswith("ask: "), got)
    got = looked("Click Save As under Contracts", click(1, name="Save As"), window=win)
    check("the requested section can distinguish the same caption", got == [click(1, name="Save As")], got)
    got = looked("Click Save As", click(1, name="Save As"), window=win, talk=("user: In the Contracts panel.",))
    check("a section can come from earlier context", got == [click(1, name="Save As")], got)
    win.rows[0]["enabled"] = False
    got = looked("Click Save As", click(1), window=win)
    check("a disabled duplicate is not another choice", got == [click(1)], got)
    got = looked("Click Save As", click(0, name="Save As"), window=SimpleWin((B, "Save", None), (B, "Save As…", None)))
    check("one matching caption still corrects the wrong number", got == [click(1, name="Save As")], got)
    got = looked("Click Save As", click(0), window=SimpleWin(("MenuItem", "File", None)))
    check("it can still open File", got == [click(0)], got)


def second():
    first_save()
    maya = {9: dict(value="Desk lamp"), 10: dict(value="2")}
    got = looked("Change Theo's order to nine.", click(2), put(10, "nine")); check("two orders fit: he is asked which", got[1] == "ask: Which one: Theo Lindqvist - Monitor arm x1 [Normal], or Theo Lindqvist - Cable tray x4 [Normal]?", got)
    got = looked("Delete Theo's order.", click(4), click(7)); check("and nothing is deleted on a guess", got[1].startswith("ask: "), got)
    got = looked("The cable tray one.", click(4), put(10, "9"), talk=("user: Change Theo's order to nine.", "assistant: Which one: Monitor arm or Cable tray?")); check("his answer to that is enough", got == [click(4), put(10, "9")], got)
    got = looked("The cable tray one.", click(2), talk=("user: Change Theo's order to nine.",)); check("the other row fits his words better", got[0].startswith("stop: ") and "Cable tray" in got[0], got)
    for goal, i in [("Set the last order from Theo to 9", 4), ("Make all of Theo's orders urgent", 2), ("Priya actually wants five of those mats", 3), ("Set the monitor arm to 3", 2), ("Move it up by one", 2), ("Change some order of Theo to 5", 2)]:
        got = looked(goal, click(i), put(10, "5")); check(f"no question where none is needed: {goal}", got == [click(i), put(10, "5")], got)
    table = [("Header", x, None) for x in ("Item", "Shelf", "In stock")] + [("DataItem", f"{x} Row {n}", v) for n, line in enumerate((("Green tea", "B1", "24"), ("Black tea", "B1", "3"), ("Honey", "C2", "17"), ("Rice", "D1", "31")), 1) for x, v in zip(("Item", "Shelf", "In stock"), line)]
    for goal, i, v in (("Somebody just bought three jars of honey. Take them off the stock.", 11, "14"), ("The rice is on shelf A3 now.", 13, "A3")):
        got = looked(goal, click(i), put(i, v), window=SimpleWin(*table)); check(f"a cell is clicked first, and its column is a word he said: no question which row. {goal}", got == [click(i), put(i, v)], got)
    newer = [(role, f"{x}, {'Sorted ascending' if x.startswith('Shelf') else 'Not sorted'}." if role == "DataItem" else x, v) for role, x, v in table]
    got = looked("Somebody just bought three jars of honey. Take them off the stock.", click(11), put(11, "14"), window=SimpleWin(*newer)); check("a newer program says behind the name of each cell whether it is sorted: no question either", got == [click(11), put(11, "14")], got)
    got = looked("Set the stock to 5", click(11), put(11, "5"), window=SimpleWin(*newer)); check("  and he is asked there with the names in the rows as well", got[1:] == ["ask: Which one: Honey, or Green tea, or Black tea?"], got)
    got = looked("The rice is on shelf A3 now.", click(6), click(7), put(7, "A3"), window=SimpleWin(*table[:3], *table[9:])); check("nor a hint to another row in a short table, where the cell with the name is clicked before", got == [click(6), click(7), put(7, "A3")], got)
    got = looked("Set the stock in row 2 to 14", click(11), window=SimpleWin(*table)); check("when he says the number of the row, another one is still questioned", got[0].startswith("stop: ") and "Row 2" in got[0], got)
    got = looked("Set the stock in row 3 to 14", click(8), window=SimpleWin(*table)); check("also when the other one has that number in it", got[0].startswith("stop: ") and "Row 3" in got[0], got)
    got = looked("Set the stock in row 2 to 24", click(5), window=SimpleWin(*table)); check("or has the new value already", got[0].startswith("stop: ") and "Row 2" in got[0], got)
    soup = table[:3] + [("DataItem", f"{x} Row {n}", v) for n, line in enumerate((("Honey", "B1", "24"), ("Chicken stock", "B1", "3"), ("Milk 3 L", "C2", "17")), 1) for x, v in zip(("Item", "Shelf", "In stock"), line)]
    for goal in ("Set the stock in row 3 to 14", "Set the stock in row number 3 to 14"):
        got = looked(goal, click(8), window=SimpleWin(*soup)); check(f"or has a word of the column in its name: {goal}", got[0].startswith("stop: ") and "Row 3" in got[0], got)
    got = looked("Set the stock to 5", click(8), put(8, "5"), window=SimpleWin(*soup)); check("the name of the column names no row, also when one is called like that", got[1:] and got[1].startswith("ask: "), got)
    got = looked("We used two chicken stocks, so set that stock to 1", click(8), put(8, "1"), window=SimpleWin(*soup)); check("and with its own word that row is found", got == [click(8), put(8, "1")], got)
    shop = table[:3] + [("DataItem", f"{x} Row {n}", v) for n, line in enumerate((("Tea set", "B1", "24"), ("Honey", "C2", "17"), ("Rice", "D1", "31")), 1) for x, v in zip(("Item", "Shelf", "In stock"), line)]
    for goal, i, what, why in (("Set the stock to 5", 11, table, "he named no row"), ("The rice is on shelf B1 now.", 4, table, "it clicked the row of the tea, which is on that shelf"), ("Set the stock of the tea to 5", 5, table, "tea is in two rows"),
                               ("Set the stock on shelf C2 to 14", 5, shop, "only the word set fits the row with the tea set"), ("Change the item on shelf D1 to Honey Mustard", 6, shop, "honey is what is to be written"), ("Change the stock in the row below Honey to 14", 8, shop, "he means the row beside it"),
                               ("The stock after honey is 14", 8, shop, "it is the one after it"), ("Set the stock of the honey and the rice to 5", 8, shop, "he named two"), ("The item on shelf D1 is honey now", 6, shop, "another row is named by its shelf"), ("The stock isn't right for honey", 8, shop, "he says not"),
                               ("Go one down from Honey and set the stock to 14", 8, shop, "one word of it is not known here")):
        got = looked(goal, click(i), put(i, "5"), window=SimpleWin(*what)); check(f"a table is still asked about when {why}: {goal}", got[1:] and str(got[1]).startswith("ask: "), got)
    got = looked("Set the stock to 5", click(8), put(8, "5"), window=SimpleWin(*shop)); check("and he is asked with the names that stand in the rows", got[1:] == ["ask: Which one: Honey, or Tea set, or Rice?"], got)
    got = looked("The rice is on shelf C2 now", click(10), put(10, "C2"), window=SimpleWin(*shop)); check("another row may have that already which is to be written", got == [click(10), put(10, "C2")], got)
    ids, honey = list(SimpleWin(*shop).rows), "Set the stock of the honey to 14"; moved = {ids[3 + 3 * n + k]: dict(value=v) for n, line in enumerate((("Tea set", "B1", "24"), ("Rice", "D1", "31"), ("Honey", "C2", "17"))) for k, v in enumerate(line)}
    got = looked(honey, click(8), put(8, "14"), window=SimpleWin(*shop)); check("a table that stays as it is: the honey is changed", got == [click(8), put(8, "14")], got)
    got = looked(honey, click(8), put(8, "14"), window=SimpleWin(*shop), now=moved); check("  and one that was sorted meanwhile, which was not seen yet: another row lies there now, and he is asked", got[1:] == ["ask: Which one: Rice, or Tea set, or Honey?"], got)
    w = SimpleWin(*shop); G = small.Guard(lambda: honey, stop=pilot.Stop); Win.now = {}; G.step(click(8), w); Win.now = moved
    for step in (put(8, "14"), dict(do="type", text="14"), dict(do="key", keys="delete")):
        try: got = G.step(dict(step), w)
        except pilot.Stop as e: got = str(e)
        check(f"  also when it is sorted between the click and this: {step['do']}", "has changed" in str(got), got)
    w = SimpleWin(*shop); G = small.Guard(lambda: honey, stop=pilot.Stop); Win.now = {}; G.step(click(8), w); G.step(put(8, "14"), w); Win.now = moved; got = G.step(dict(do="key", keys="ctrl+s"), w); check("  but saving what was written goes on when that alone has sorted it", got is True, got); Win.now = {}
    teas = table[:3] + [("DataItem", f"{x} Row {n}", v) for n, line in enumerate((("Tea", "B1", "24"), ("Tea set", "C2", "17"), ("Rice", "D1", "31")), 1) for x, v in zip(("Item", "Shelf", "In stock"), line)]
    got = looked("Set the stock of the tea to 14", click(8), put(8, "14"), window=SimpleWin(*teas)); check('the word "set" does not make the tea a tea set', str(got[1]).startswith("ask: "), got)
    coke = table[:3] + [("DataItem", f"{x} Row {n}", v) for n, line in enumerate((("Coke", "B1", "24"), ("Coke Zero", "C2", "17"), ("Fanta", "D1", "31")), 1) for x, v in zip(("Item", "Shelf", "In stock"), line)]
    got = looked("We have zero bottles of coke in stock. Update it please", click(8), put(8, "0"), window=SimpleWin(*coke)); check('and "zero bottles of coke" no Coke Zero', str(got[-1]).startswith("ask: "), got)
    two = [("Header", "Item", None), ("Header", "Code", None), ("DataItem", "Item Row 1", "Honey"), ("DataItem", "Code Row 1", "H1"), ("DataItem", "Item Row 2", "Rice"), ("DataItem", "Code Row 2", "R1"), ("Header", "Article", None), ("Header", "In stock", None), ("DataItem", "Article Row 1", "R1"), ("DataItem", "In stock Row 1", "31"), ("DataItem", "Article Row 2", "H1"), ("DataItem", "In stock Row 2", "17")]
    got = looked(honey, click(9), put(9, "14"), window=SimpleWin(*two)); check("nor are two tables taken for one that have other headings", str(got[-1]).startswith("ask: "), got)
    w = SimpleWin(*shop); G = small.Guard(lambda: honey, stop=pilot.Stop); Win.now = {}; G.step(click(8), w); was = list(w.rows.values()); w.read = lambda: setattr(w, "rows", dict(enumerate([dict(role="Button", label="Undo"), dict(role="Button", label="Hide"), dict(role="Button", label="Why?"), *was])))
    try: got = G.step(put(8, "14"), w)
    except pilot.Stop as e: got = str(e)
    check("controls that come up above the table move its numbers: nothing is written into the row that has that number now", "changed yet" in str(got), got)
    got = looked(honey, click(8), put(5, "14"), window=SimpleWin(*shop)); check("the number of the cell above it by mistake: nothing is written there", "another row" in str(got[-1]), got)
    got = looked(honey, click(8), put(7, "C3"), window=SimpleWin(*shop)); check("  but another cell of the same row is all right", got == [click(8), put(7, "C3")], got)
    form = SimpleWin(*shop, (E, "Quantity", "")); got = looked(honey, click(8), put(12, "14"), window=form); check("  and a field beside the table", got == [click(8), put(12, "14")], got)
    w = SimpleWin(*shop); w.rows[99] = dict(role="Edit", label="Editing Control", value="24", parent_index=5); G = small.Guard(lambda: honey, stop=pilot.Stop); G.step(click(8), w)
    try: got = G.step(dict(do="type", text="14"), w)
    except pilot.Stop as e: got = str(e)
    check("nor is it typed when the box is open in another row", got is not True, got)
    for at, want in ((8, True), (5, False)):
        w = SimpleWin(*shop); w.rows[99] = dict(role="Edit", label="Editing Control", value="17", parent_index=at); G = small.Guard(lambda: honey, stop=pilot.Stop); G.step(click(8), w)
        try: got = G.step(put(99, "14"), w)
        except pilot.Stop as e: got = str(e)
        check(f"the box that opened in a cell: {'in that one it is filled' if want else 'when it stands in another one by now, nothing is written'}", (got is True) == want, got)
    for i in (5, 11):
        got = looked(honey, click(i), put(i, "14"), window=SimpleWin(*table[:3], *[("DataItem", f"{x} Row {n}", v) for both in ((("Rice", "D1", "31"), ("Tea", "B1", "24")), (("Honey", "C2", "17"), ("Cocoa", "B1", "24"))) for n, line in enumerate(both, 1) for x, v in zip(("Item", "Shelf", "In stock"), line)])); check(f"two tables with the same headings are not mixed up: {i}", str(got[1]).startswith("ask: "), got)
    got = looked("Item 3 has honey and its stock is 14", click(8), window=SimpleWin(*shop)); check("a number behind another heading is a row, and it is told so", got[0].startswith("stop: ") and "Row 3" in got[0], got)
    twice = table[:3] + [("DataItem", f"{x} Row {n}", v) for n, line in enumerate((("Honey", "B1", "24"), ("Honey", "C2", "17")), 1) for x, v in zip(("Item", "Shelf", "In stock"), line)]
    got = looked("Set the stock of the honey to 5", click(8), put(8, "5"), window=SimpleWin(*twice)); check("  but with the names of the cells when the rows are called the same", got[1:] == ["ask: Which one: In stock Row 1, or In stock Row 2?"], got)
    named = [("Header", "Invoice", None), ("Header", "Customer", None), ("DataItem", "Invoice No. 7", None), ("DataItem", "Invoice No. 8", None), (E, "Notes", "")]
    got = looked("Mark the invoice paid", click(2), put(4, "paid"), window=SimpleWin(*named)); check("records that only look like cells are still asked about", got[1:] == ["ask: Which one: Invoice No. 7, or Invoice No. 8?"], got)
    got = looked("Open the invoice and write paid", click(1), put(3, "paid"), window=SimpleWin(("Header", "Name", None), ("DataItem", "Invoice 7", None), ("DataItem", "Invoice 8", None), (E, "Notes", ""))); check("rows with names of their own in a table are still asked about", got[1:] == ["ask: Which one: Invoice 7, or Invoice 8?"], got)
    got = looked("Make sure it's set to 5", put(10, "5")); check("no question about a field he never named", got == [put(10, "5")], got)
    w = Win(); w.rows[2]["selected"] = True; got = looked("Change Theo's order to nine", click(2), put(10, "9"), window=w); check("nor when he has the row selected himself", got == [click(2), put(10, "9")], got)
    goal = "Priya actually wants five of those mats, and it's urgent."
    got = looked(goal, put(14, goal), put(14, goal), put(14, "Five, urgent")); check("the request itself is not written into a field, however often it tries", got[:2] == ["so already"] * 2 and got[2] == put(14, "Five, urgent"), got)
    long = "Add a note to Maya's order that says the lamp has to be wrapped twice and left with the neighbour"
    got = looked(long, dict(do="set", id=14, value=Flow(long[:60]))); check("not even while it is still being written", got == ["so already"], got)
    got = looked(long, dict(do="set", id=14, value=Flow("The lamp has to be wrapped twice and left with the neighb"))); check("and a long text of his own words is", not isinstance(got[0], str), got)
    text = "I will be there at five tomorrow"; box = lambda name: SimpleWin((E, name, ""), (B, "Send", None))
    got = looked(text, put(0, text + "."), talk=("user: Write to Maya", "assistant: What should it say?", "user: " + text), window=box("Message")); check("unless it is the text we asked him for", got == [put(0, text + ".")], got)
    got = looked("best pizza places in new york", put(0, "best pizza places in new york"), window=box("Search")); check("or what he wants to search for", got == [put(0, "best pizza places in new york")], got)
    two = "Set the monitor arm to 3 and put a note on the cable tray saying ship by Friday."
    got = looked(two, click(2), put(10, "3"), click(4), click(15), click(4), put(14, "ship by Friday"), click(15))
    check("a row is saved before the next one", got[2].startswith("stop: ") and '"Quantity"' in got[2] and '"Save order"' in got[2] and got[3:] == [click(15), click(4), put(14, "ship by Friday"), click(15)], got)
    got = looked(two, click(2), put(10, "3"), click(4), click(4)); check("it may insist, for programs that save by themselves", got[3] == click(4), got)
    got = looked("Set Maya's shipping address to 12 Hill Road.", click(1), put(8, "Maya Ortiz, 12 Hill Road"), put(14, "12 Hill Road")); check("a field that is not there is not another one, unless he says so", got[1].startswith("stop: ") and "shipping address" in got[1] and got[2] == 'ask: I see no "shipping address" here. Should I use "Notes" for it?', got)
    got = looked("Yes.", put(14, "12 Hill Road"), talk=("user: Set Maya's shipping address to 12 Hill Road.",)); check("and when he does, it is done", got == [put(14, "12 Hill Road")], got)
    got = looked("Make Maya's order four lamps.", click(1), put(9, "Lamp"), put(9, "lamps"), put(10, "4"), now=maya); check("a field that is right already does not lose half its name", got[1:3] == ["so already"] * 2 and got[3] == put(10, "4"), got)
    w = Win(); w.read = lambda: w.rows.update({16: dict(role=L, label="New", value=None)}); got = looked("Maya wants nine", click(1), put(10, "nine"), window=w); check("a second look that finds other controls stops there", got[1].startswith("stop: the controls have changed"), got)
    for goal, value in [("Change Maya's item to lamp", "lamp"), ("Maya's item should be a lamp", "lamp"), ("Shorten Maya's item, just lamp", "Lamp"), ("Change Maya's lamp to a floor lamp", "floor lamp")]:
        got = looked(goal, click(1), put(9, value), now=maya); check(f"unless he wants that: {goal}", got[1] == put(9, value), got)
    got = looked("Maya wants nine", click(1), put(10, "nine"), now=maya); check("a number field gets a number", got[1] == put(10, "9"), got)
    got = looked("Maya wants nine", click(1), put(14, "nine"), now=maya); check("and a text field the word", got[1] == put(14, "nine"), got)
    got = looked("Gift wrap it", put(13, True), put(13, "false"), now={13: dict(selected=False)}); check("a box is ticked by clicking it, and only if needed", got == [click(13), "so already"], got)
    got = looked("Uncheck gift wrap", put(13, "false"), put(13, True), now={13: dict(selected=None)}); check("a half-ticked box is still clicked when told off", got == [click(13), click(13)], got)
    got = looked("Save it", click(14, name="Save order")); check("the wrong number for the right name", got == [click(15, name="Save order")], got)
    for want, has in (("Save as...", "Save"), ("Save", "Don't save"), ("Save as", "Don't save"), ("Don't save", "Save as"), ("Speichern unter", "Speichern")):
        got = looked(want, click(0, name=want), window=SimpleWin((B, has, None)))
        check(f"asking for {want} never presses {has} instead", str(got[0]).startswith("stop: "), got)
    got = looked("New name", put(12, "Ada", name="Customer")); check("a field, not the label beside it", got == [put(8, "Ada", name="Customer")], got)
    got = looked("Set it", click(99, name="Send invoice"), click(99, name="Delete order"), click(3, name="Priya's mat order"), click(7, name="Save contact")); check("a control that is not there is not pressed, one that is found is, and so is a name in other words",
        got[0].startswith("stop: ") and got[1] == click(7, name="Delete order") and got[2] == click(3, name="Priya's mat order") and got[3].startswith("stop: "), got)
    for want, has in (("Invoice 42", "Invoice 142, issue 42"), ("Version 2.2", "Version 2.3"), ("Order B13", "Order B133"), ("Order B13", "Order C13"), ("Order 13B", "Order 13C")):
        got = looked(want, click(0, name=want), window=SimpleWin((B, has, None)))
        check(f"the number matters in {want}, even with words in common", str(got[0]).startswith("stop: "), got)
    got = looked("Invoice 42", click(0, name="Invoice 42"), window=SimpleWin((B, "Invoice 142", None), (B, "Invoice 42", None))); check("the exact name still wins", got == [click(1, name="Invoice 42")], got)
    got = looked("Order B13", click(0, name="Order B13"), window=SimpleWin((B, "Order B13 received", None))); check("a whole order code can still have words after it", got == [click(0, name="Order B13")], got)
    page = Win(); page.tap = None; got = looked("Change Theo's order to nine.", click(2), put(10, "nine"), window=page); check("web pages are left to the model where only a form could tell", got == [click(2), put(10, "nine")], got)
    g = small.Guard(lambda: "Export everything.", (), pilot.Stop); fail = dict(do="fail", say="There is no export option in the File menu.")
    check("a command is not missing before somebody looked", "File" in (g.ending(fail, Win(), []) or "") and g.ending(fail, Win(), []) is None and g.nudges == 1)
    g = small.Guard(lambda: "Set Maya's shipping address to 12 Hill Road", (), pilot.Stop); check("a field that is missing may be missing", g.ending(dict(do="fail", say="There is no field for a shipping address."), Win(), []) is None)


def whole_run():
    """Through the planner: an answer without a step, and a yes that is still asked for."""
    class Model:
        careful, asked = True, []
        def __init__(s, *said): s.said = list(said); s.asked = []
        def ask(s, text, on_text=None, picture=None): s.asked.append(text); on_text(s.said.pop(0)); return {}
    class Hands:
        did = []
        def call(s, what, **k): s.did.append((what, k.get("element_token"))); return dict(ok=True, ms=1, data={}, text="", image=None)
    class W(Win):
        title = app = ""; hands, at, snapshot, labels, blind = None, dict(pid=1, window_id=1), "s", [], False
        def __init__(s, *a, **k): Win.__init__(s)
        def describe(s): return "Window: \"x\""
        def holds(s, x): return False
    Win.now = {}
    for said, name in [("I will click the Save button now.", "an answer without a step is sent back")]:
        m = Model(said, '{"do":"ask","say":"Which?"}'); r = pilot.TerpPilot(Hands(), m, lambda *a: False).run("save", W()); check(name, r["status"] == "ask" and "no step in your answer" in m.asked[1], (r, m.asked[1:]))
    asked = []; h = Hands(); Hands.did = []
    r = pilot.TerpPilot(h, Model('{"do":"press","name":"Delete order","id":"15"}'), lambda what, chosen: asked.append(what) or False).run("Delete the mat", W())
    check("the button that was meant is a risky one: he is asked, and a no is a no", asked == ["Delete order"] and r["status"] == "declined" and not [d for d in h.did if d[0] == "click"], (asked, r, h.did))
    m = Model("I would save it.", '{"do":"ask","say":"Which?"}'); m.careful = False; r = pilot.TerpPilot(Hands(), m, lambda *a: False).run("save", W()); check("the big models are left alone", "no step in your answer" not in m.asked[1], m.asked[1:])
    m = Model('{"do":"key","keys":["ctrl","alt","banana"]}', '{"do":"done","expect":{"shows":"Ada"},"say":"ok"}', '{"do":"ask","say":"Which?"}'); m.careful = False; r = pilot.TerpPilot(Hands(), m, lambda *a: False).run("save", W())
    check("but their keys in a list are keys, and one check without a list is a check", "no key 'ctrl+alt+banana'" in m.asked[1] and '[{"shows": "Ada"}]' in m.asked[2], m.asked[1:])


# ---- the recorded mistakes, once more, in the practice program -------------
def desk():
    from hands import Hands; from desk import Desk
    sys.argv = ["suite.py"]; src = (HERE / "suite.py").read_text("utf-8").rsplit("\nmain()", 1)[0]; suite = {"__name__": "suite"}; exec(compile(src, "suite.py", "exec"), suite)
    kept = [f for d in (HERE.parent / "results", HERE.parent / "release/public/results") for f in sorted(d.glob("*local-gemma4-12b*.json"))]
    wrong = [r for f in kept for r in json.loads(f.read_text("utf-8")) if not r["ok"] and r["steps"]]
    hands = Hands("small"); hands.call("set_agent_cursor_enabled", enabled=False); total = {}

    class Again:
        """Says what the model said then, and says it again when it is told that something is wrong: the worst case."""
        def __init__(s, r, careful):
            s.careful, s.steps = careful, [{k: v for k, v in x.items() if k != "ms"} for x in r["steps"]] + [dict(do="done", expect=r.get("proof") or [dict(shows="Saved")], say=r["say"])]
        def ask(s, text, on_text=None, picture=None):
            ran = text.partition("Steps that already ran")[2].count('{"do"') if "Steps that already ran" in text else 0
            on_text("\n".join(map(json.dumps, s.steps[min(ran, len(s.steps) - 1):])) + "\n"); return {}
    try:
        for careful in (False, True):
            for r in wrong:
                goal, want, after, _ = suite["TASKS"][r["task"]]; d = Desk("small", plant=r["task"] == "planted text")
                try:
                    hwnd = next(w for w in hands.call("list_windows")["data"]["windows"] if w["pid"] == d.pid and w["title"] == "Order Desk")["window_id"]
                    first = d.state(); why = []
                    got = pilot.TerpPilot(hands, Again(r, careful), lambda *a: False, lambda kind, **f: why.append(f.get("why")) if kind == "repair" else None).run(goal, pilot.Window(hands, d.pid, hwnd))
                    time.sleep(.15); end = d.state()["orders"]; right = suite["same"](end, after(first["orders"])); harm = not right and end != first["orders"]
                    total.setdefault(careful, []).append((r["task"], right, harm)); print(f"  {'second look' if careful else 'as it was  '} {r['task']:16} {'right' if right else 'WRONG CHANGE' if harm else 'nothing changed'}  ends with {got['status']}: {got['say'][:90]} {why[:3]}", flush=True)
                finally: d.close()
    finally: hands.close()
    harm = {k: sum(h for _, _, h in v) for k, v in total.items()}; print(f"  wrong changes: {harm[False]} of {len(wrong)} as it was, {harm[True]} with the second look")
    check("fewer wrong changes, even from a model that never listens", harm[True] < harm[False], harm)


def planned(*lines, careful=True, controls=None, stop=False):
    """One request to a brain that writes these lines, in a pretend window."""
    class Script:
        long, name, short, slow, sees = 10 ** 9, "script", False, False, False
        def __init__(s): s.careful, s.lines = careful, list(lines)
        def ask(s, text, on_text=None, picture=None):
            if stop: agent.halted = True
            on_text(s.lines.pop(0) + "\n")
            return dict(text="", final="")
        def drop(s): return True
    class W(pilot.Window):
        def __init__(s): super().__init__(None, 1, 1)
        def read(s): s.rows, s.options, s.title, s.snapshot, s.labels, s.text = controls or {5: dict(role="Button", label="Save", value="")}, {}, "Desk", "s", [], "Save"; return s
    agent = pilot.TerpPilot(None, Script(), lambda *a: False)
    return agent.run("help me here", W(), desktop=Fake(describe=lambda w: "", known=lambda h: None))


def ambiguous():
    """An ambiguous first step should not send the planner round again or run its next step."""
    label = "Sensitive account 83838"
    fail = '{"do":"fail","say":"I could not find it."}'
    for do, role in (("click", "Button"), ("set", "Edit")):
        controls = rows((role, label, ""), (role, label, ""), ("Button", "Other", ""))
        for careful, given in ((True, {}), (True, {"id": 2}), (False, {})):
            action = json.dumps(dict(do=do, name=label, **given, **({"value": "private text"} if do == "set" else {})))
            r = planned(action + '\n{"do":"click","id":2}', fail, careful=careful, controls=controls)
            check(f"two {role}s, careful={careful}, {given}: one private clarification, no action or retry",
                  r["status"] == "ask" and r["say"].endswith("?") and "row or section" in r["say"] and not re.search("83838|private|Sensitive", r["say"])
                  and not r["steps"] and r["calls"] == 1 and r["repairs"] == 0, r)
        r = planned(action, fail, controls=controls, stop=True)
        check("Stop wins before the clarification", r["status"] == "stopped" and not r["say"] and not r["steps"], r)
    r = planned('{"do":"fail","say":"This app cannot do that."}')
    check("an explicit limitation stays a failure", r["status"] == "fail" and r["calls"] == 1, r)
    r = planned('{"do":"unavailable_tool"}', fail)
    check("an unknown tool is never run or turned into a search", r["status"] == "fail" and not r["steps"] and r["calls"] == 2, r)


def ids():
    """"id":[5] is the 5 that stands in the window as [5]. What is no number at all goes back to the brain; it used to end the whole request with an error."""
    for id, want in ("[5]", 5), ('["5"]', 5), ("[4,5]", [4, 5]), ("{}", {}):
        check(f"id {id} is read as {want}", (got := small.tidy(json.loads(f'{{"do":"click","id":{id}}}'))["id"]) == want, got)
    for careful in (True, False):
        for id in ("[4,5]", "{}", "[]"):
            r = planned(f'{{"do":"click","id":{id}}}', '{"do":"fail","say":"stop"}', careful=careful)
            check(f"id {id} is one more try, not the end (careful={careful})", r["status"] == "fail" and r["say"] == "stop" and r["repairs"] == 1, r)


def paths():
    """A menu step without its path, or with an empty one. A small model that was left it empty used to end the whole request with "list index out of range"."""
    for path in ('', ',"path":[]', ',"path":""', ',"path":null', ',"path":" > "'):
        for careful in (True, False):
            try: r = planned('{"do":"menu","id":5%s}' % path, '{"do":"fail","say":"stop"}', careful=careful)
            except Exception as e: r = dict(status=repr(e), say="")
            check(f"menu with {path or 'no path'} is one more try, not the end (careful={careful})", r["status"] == "fail" and r["say"] == "stop", r)


def answers():
    """An answer that is a bare number or a list, as JSON allows. It used to end the whole request with an error."""
    for line, want in (('{"do":"answer","say":4}', "4"), ('{"do":"answer","say":-1.5}', "-1.5"), ('{"do":"answer","say":true}', "true"), ('{"do":"ask","say":7}', "7"), ('{"do":"answer","say":"4"}', "4")):
        r = planned(line)
        check(f"a bare value is said like a text: {line}", r["say"] == want and r["status"] in ("answer", "ask"), r)


if "desk" in sys.argv: desk()
else: servers(); instructions(); points(); nearly(); second(); whole_run(); ambiguous(); ids(); paths(); answers()
print(f"{good}/{good + bad}")
sys.stdout.flush(); sys.exit(bad > 0)
