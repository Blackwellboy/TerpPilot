"""What a model writes comes in pieces of any size, and the steps have to be the same wherever it is cut. Made-up answers, thousands of them and always the same ones,
are read letter by letter, in random pieces and in one piece. A long text that is typed while it is still being written never shows a letter that has to be taken back.
Damaged answers, code blocks, words round the steps and very long answers too. No model, no window.    python lab/stepsdeep_test.py"""
from here import LAB, ROOT, SCRATCH
import json, random, sys, time, warnings
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from steps import Flow, Steps, brief, inside, loosely, mend, short, text_at, wording

warnings.simplefilter("ignore", SyntaxWarning)            # Python about slashes in made-up nonsense
R, failed, count = random.Random(20), 0, 0
LONG = "The lamp has to be wrapped twice and then left at the desk. "
WORDS = ["lamp", "blue", "Grüße", "日本語", "🚣🏽", "👩‍🚀", "שלום", "٣٤", "\u2028", "a\\b", "C:\\new", "{x}", "}", "[1]", '"hi"', "click 5", "it's", "ok,", "— so", "\ttab", "\\", "\\u00e9", "é", "50%", "done"]


def check(name, ok, more=""):
    global failed, count
    count += 1; failed += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else ascii(more)[:900], flush=True)


def tries(work):
    try: return work()
    except Exception as e: return f"{type(e).__name__}: {e}"


def key(step): return "text" if step["do"] == "type" else "value"


def read(text, cuts=()):
    """The steps, what went wrong on the way, and how many texts were given out before they were over."""
    s, out, seen, wrong, at = Steps(), [], {}, [], 0
    for cut in (*cuts, len(text)):
        out += s.add(text[at:cut]); at = cut
        if s.flow:
            n, now = len(s.all) - 1, s.flow[key(s.flow)].text
            if not now.startswith(seen.get(n, "")): wrong.append(("taken back", seen[n][-30:], now[-30:]))
            seen[n] = now
    out += s.end()
    for n, early in seen.items():
        if not str(s.all[n][key(s.all[n])]).startswith(early): wrong.append(("not what it became", early[-30:], str(s.all[n])[-60:]))
    if out != s.all: wrong.append(("not all of them kept", out, s.all))
    if s.flow or any("late" in x for x in s.all): wrong.append(("left open", s.all))
    return out, wrong, len(seen)


def ways(text, some=2):
    """In one piece, letter by letter, and cut anywhere."""
    yield ()
    yield range(1, len(text))
    for _ in range(some): yield sorted(R.sample(range(len(text) + 1), min(len(text), R.randint(1, 15))))


def same(name, text, want, small=False):
    """small: only in pieces as small as they really come, for what is forgiven in a text that is typed while it comes."""
    for cuts in ([range(n, len(text), n) for n in (1, 2, 3, 5, 9, 14)] if small else ways(text, 6)):
        got = tries(lambda: read(text, cuts))
        if isinstance(got, str) or got[0] != want or got[1]: return check(name, False, (list(cuts)[:20], got))
    check(name, True)


def words(long=False): return "".join(R.choice(WORDS) + (" " if R.random() < .9 else "\n") for _ in range(R.randint(14, 40) if long else R.randint(0, 5))).strip()


def step():
    n, long = R.choice((0, 7, R.randint(1, 400))), R.random() < .35
    return R.choice([lambda: dict(do="click", id=n), lambda: dict(do="set", id=n, value=words(long)), lambda: dict(do="set", id=n, value=words(long), add=True), lambda: dict(do="set", name="Notes: \"new\"", id=n, value=words(long)),
        lambda: dict(do="set", name="New name", value=words(long)), lambda: dict(do="type", text=words(long)), lambda: dict(do="menu", path=["File", "Save as..."]), lambda: dict(do="menu", id=n, path=["Format", "Bold"]), lambda: dict(do="key", keys="ctrl+shift+s"),
        lambda: dict(do="scroll", way="down", id=n), lambda: dict(do="scroll", to="the \"end\""), lambda: dict(do="look"), lambda: dict(do="answer", say=words(long) or "Yes."), lambda: dict(do="tab", id=n, window=2, say="Here."), lambda: dict(do="point", target="the red dot", at=[n, 5]),
        lambda: dict(do="done", expect=[dict(shows=words()), dict(id=n, value=words()), dict(id=n, selected=False), dict(changed=3)], say=words() or "Ok."), lambda: dict(do="go", url="https://example.com/a?b={c}", say="Here.")])()


def written(step):
    way = R.randrange(6)
    if way < 3: return brief(step)
    # one step over several lines: not for objects within objects
    return json.dumps(step, ensure_ascii=way == 3, separators=(",", ":") if way == 4 else None, indent=2 if way == 5 and step["do"] != "done" else None)


# ---- the same steps, wherever it is cut ----
bad, streamed, total = [], 0, 0
for _ in range(700):
    want = [step() for _ in range(R.randint(1, 5))]
    text = R.choice(["", "", "Sure.\n", "Two steps {like this}, then done.\n\n```json\n", "```\n"]) + "\n".join(map(written, want)) + R.choice(["", "\n", "\n```", "\n```\nThat is all of it.", "\n\n"])
    for cuts in ways(text):
        got, wrong, n = read(text, cuts); streamed += n; total += 1
        if got != want or wrong: bad.append((text, [(a, b) for a, b in zip(got, want) if a != b][:1] or (len(got), len(want)), wrong))
check(f"made-up answers read {total} times, the same steps in every way of cutting", not bad, (len(bad), min(bad, key=lambda b: len(b[0])) if bad else ""))
check("many of them had a text that was given out while it came", streamed > 300, streamed)

A, B, L = dict(do="click", id=3), dict(do="click", id=7), LONG * 3
for name, text, want in [
    ("Windows line ends", 'click 3\r\nset 5 "a"\r\n{"do":"click","id":7}\r\n', [A, dict(do="set", id=5, value="a"), B]),
    ("a list with dashes, stars and quotes in front", '- click 3\n* click 7\n> click 3\n`click 7`\n  click 3', [A, B, A, B, A]),
    ("curly quotes", "set 5 “a \"b\" c”\nanswer “Yes.”\nclick 3", [dict(do="set", id=5, value='a "b" c'), dict(do="answer", say="Yes."), A]),
    ("steps on one line", '{"do":"click","id":3}{"do":"click","id":7} and {"do":"click","id":3}', [A, B, A]),
    ("a list on one line, with a long text in it", json.dumps([A, dict(do="type", text=L), B]), [A, dict(do="type", text=L), B]),
    ("line breaks as they are, between the quotes", 'set 5 "one\ntwo"\nclick 3\nanswer "a \\"b\n\nc\\" d"\nclick 7', [dict(do="set", id=5, value="one\ntwo"), A, dict(do="answer", say='a "b\n\nc" d'), B]),
    ("an object that is the text of a short step is not run", 'set 5 {"do":"click","id":7}\nclick 3', [dict(do="set", id=5, value='{"do":"click","id":7}'), A]),
    ("a step that is only talked about", 'I could say "click 7" or look for it.\nThen look.\nClick 7 is wrong.\nclick 3', [A]),
    ("a step in a text is no step", json.dumps(dict(do="set", id=5, value='x {"do":"click","id":7} y')) + "\nclick 3", [dict(do="set", id=5, value='x {"do":"click","id":7} y'), A]),
    ("half a pair of an emoji, written as numbers", json.dumps(dict(do="type", text="🚣" * 40 + L)) + "\nclick 3", [dict(do="type", text="🚣" * 40 + L), A]),
    ("backslashes right before the last quote", 'type "' + L + '\\\\\\\\"\nclick 3', [dict(do="type", text=L + "\\\\"), A]),
    ("a quote within a long text", 'type "' + L + '\\"' + L + '\\""\nclick 3', [dict(do="type", text=L + '"' + L + '"'), A]),
    ("an empty line and a list in a long text", 'set 5 "' + L + '\n\n- one\n- two\nLook at it: now"\nclick 3', [dict(do="set", id=5, value=L + "\n\n- one\n- two\nLook at it: now"), A]),
    ("add, that only comes behind a long text", json.dumps(dict(do="set", id=5, value=L, add=True)) + "\nclick 3", [dict(do="set", id=5, value=L, add=True), A]),
    ("add in front of a long text", 'add 5 "' + L + '"\nclick 3', [dict(do="set", id=5, value=L, add=True), A]),
    ("a last line without its end", 'click 3\nclick 7', [A, B]),
    ("a last object without its bracket, after a complete value", 'click 3\n{"id":7,"do":"click"', [A, B]),
    ("a number cut off at the end could have more digits", 'click 3\n{"do":"click","id":7', [A, dict(do='unreadable {"do":"click","id":7')]),
    ("steps under a name", '{"steps": ' + json.dumps([A, B]) + "}\nclick 3", [A, B, A]),
    ("a last line that is half a step", 'click 3\nset 5 "a', [A, dict(do='unreadable set 5 "a')]),
    ("a check of several parts over many lines", json.dumps(dict(do="done", expect=[dict(shows="a"), dict(id=5, value="b"), dict(gone="c")], say="Ok."), indent=2) + "\nclick 3", [dict(do="done", expect=[dict(shows="a"), dict(id=5, value="b"), dict(gone="c")], say="Ok."), A]),
    ("steps over many lines under a name", json.dumps(dict(steps=[A, dict(do="done", expect=[dict(shows="a"), dict(gone="c")]), B]), indent=1) + "\nclick 3", [A, dict(do="done", expect=[dict(shows="a"), dict(gone="c")]), B, A]),
    ("a comma at the start of the line", '{"do":"set","id":5,"value":"a"\n,"add":true}\nclick 3', [dict(do="set", id=5, value="a", add=True), A]),
    ("a bracket forgotten, then a short step", '{"do":"click","id":3\nclick 7\nclick 3', [A, B, A]), ("a bracket forgotten behind a comma, then an object", '{"do":"click","id":3,\n{"do":"click","id":7}\nclick 3', [A, B, A]),
    ("a bracket forgotten, then words", '{"do":"click","id":3\nNote: "this" is it.\nclick 7', [A, B]),
    ("steps under a name, one of them with a long text", json.dumps(dict(steps=[A, dict(do="type", text=L), B])) + "\nclick 3", [A, dict(do="type", text=L), B, A]),
    ("a long text without its bracket, then an object", '{"do":"set","id":5,"value":"' + L + '"\n{"do":"click","id":7}\nclick 3', [dict(do="set", id=5, value=L), B, A]),
    ("a long text without its bracket, then an object over many lines", '{"do":"type","text":"' + L + '"\n' + json.dumps(B, indent=2) + "\nclick 3", [dict(do="type", text=L), B, A]),
    ("a long text without its bracket, then short steps", '{"do":"set","id":5,"value":"' + L + '"\nclick 7\nclick 3', [dict(do="set", id=5, value=L), B, A]),
    ("add on a line of its own behind a long text", '{"do":"set","id":5,"value":"' + L + '",\n"add":true\n}\nclick 3', [dict(do="set", id=5, value=L, add=True), A]),
    ("a name with a slash that means itself, and a long text", '{"do":"set","name":"C:\\dir","id":5,"value":"' + L + '"}\nclick 3', [dict(do="set", name="C:\\dir", id=5, value=L), A]),
    ("a long text that ends with a bracket on its own line", 'type "' + L + '\n{\n"\nclick 3', [dict(do="type", text=L + "\n{\n"), A]),
    ("nothing", "", []), ("only a bracket", "{", []), ("only a fence", "```\n```", []), ("no steps", "That cannot be done {yet}. Sorry: \"no\".", [])]:
    same(name, text, want)
for name, text, want in [
    ("long text, then the last quote is forgotten: the next step is still a step", 'type "' + L + 'end\nclick 3\nclick 7\n', [dict(do="type", text=L + "end"), A, B]),
    ("the same in JSON", '{"do":"set","id":5,"value":"' + L + 'end\n{"do":"click","id":3}\nclick 7\n', [dict(do="set", id=5, value=L + "end"), A, B]),
    ("the same with an object over many lines behind it", 'type "' + L + 'end\n' + json.dumps(B, indent=2) + "\nclick 3\n", [dict(do="type", text=L + "end"), B, A]),
    ("a quoted object in the text stays text", 'type "' + L + 'end\n{\n  \\"do\\": \\"click\\",\n  \\"id\\": 7\n}"\nclick 3\n', [dict(do="type", text=L + "end\n" + json.dumps(B, indent=2)), A]),
    ("over in the middle of a long text", 'click 3\ntype "' + L + "end", [A, dict(do="type", text=L + "end")]),
    ("over behind half a sign", 'type "' + L + "\\u00e", [dict(do="type", text=L)])]:
    same(name, text, want, small=True)

bad = [got for cuts in ways('set 5 "' + L + '" click 9\nclick 3', 20) if B | dict(id=9) in (got := read('set 5 "' + L + '" click 9\nclick 3', cuts)[0]) or got[-1] != A]; check("what stands behind a long text on its line is not run", not bad, bad[:1])

# ---- as early as possible, and never too early ----
s = Steps(); got = [bool(s.add(c)) for c in 'set 5 "a"\n']; check("a short step is there with the end of its line, not before", got == [False] * 9 + [True], got)
s = Steps(); text = '{"do":"set","id":5,"value":"a}"}'; got = [bool(s.add(c)) for c in text]; check("an object is there with its last bracket, not before", got == [False] * (len(text) - 1) + [True], got)
s = Steps(); got = s.add('[{"do":"click",\n"id":3'); check("a step on two lines runs at its last bracket, before the rest of the list", not got and s.add("}") == [A] and s.add(',{"do":"click","id":7}]') + s.end() == [B], s.all)
s = Steps(); got = s.add('{"do":"set",\n"id":5,"value":' + r'"C:\new\file"')
check("the early multiline step keeps a Windows path intact", not got and s.add("}") == [dict(do="set", id=5, value=r"C:\new\file")] and not s.end(), s.all)
s = Steps(); got = s.add("click 3\nclick 7"); check("the line that is not over waits", got == [A] and s.end() == [B], got)
s = Steps(); got = s.add('{"do":"set","id":5,"value":"' + LONG * 2); f = s.flow
check("a long text begins before it is over", len(got) == 1 and got[0] is f and isinstance(f["value"], Flow) and f["value"].text == LONG * 2, got)
check("nobody may empty the box yet, 'add' can still come", f.get("late") is True)
s.add('"'); check("nor when the text is over and the object is not", f.get("late") is True and isinstance(f["value"], Flow))
s.add(',"add":true}'); check("then it is known", f == dict(do="set", id=5, value=LONG * 2, add=True) and s.flow is None, f)
s = Steps(); got = s.add('set 5 "' + LONG[:40]); check("a short text waits for its end", got == [] and s.flow is None, got)
s = Steps(); s.add('type "' + LONG); f = s.flow["text"]; s.add("\\"); a = f.text; s.add("u00"); b = f.text; s.add("e9 "); check("half a sign is not given out", (a, b, f.text) == (LONG, LONG, LONG + "é "), f.text)
s.add("\\ud83d"); a = f.text; s.add("\\udea3"); check("nor half an emoji", a == LONG + "é " and f.text == LONG + "é 🚣", f.text)
s.add("\ncli"); a = f.text; s.add("mb up"); b = f.text; s.add("\nx"); check("a new line is held back until it is known that it is no step", a == b == LONG + "é 🚣" and f.text == LONG + "é 🚣\nclimb up", (a, b, f.text))

# ---- the text that is typed while it comes ----
s = Steps(); s.add('type "' + LONG); f = s.flow["text"]; p = f.pieces(); got = [next(p)]; s.add("One. "); got.append(next(p)); s.add("Two."); got.append(next(p)); s.add('"\n'); got += p
check("piece by piece, nothing twice and nothing lost", got == [LONG, "One. ", "Two."], got)
check("and all of it again for whoever asks", str(f) == f.whole() == LONG + "One. Two." == s.all[0]["text"])
s = Steps(); s.add("click 3\n"); s.add('type "' + LONG); f = s.all[1]["text"]; p = f.pieces(); first = next(p); s.cut()
check("the answer broke off: what was there, then an error, not a text that looks whole", first == LONG and "broke off" in str(tries(lambda: list(p))) and s.flow is None, first)
s = Steps(); s.add("click 3\n"); s.cut(); check("broken off between two steps: nothing happens", s.all == [A] and s.flow is None)
f = Flow("abc"); stop = lambda: 1 / 0; check("nobody wants it any more: it stops", "ZeroDivisionError" in str(tries(lambda: f.whole(stop))))
f = Flow(""); f.end(); check("an empty text is over at once", list(f.pieces()) == [] and str(f) == "")

# ---- damaged on the way ----
bad = []
for _ in range(1500):
    good, hurt = [step() for _ in range(2)], brief(step()) if R.random() < .5 else json.dumps(step(), ensure_ascii=False)
    at, how = R.randrange(len(hurt)), R.randrange(4)
    if hurt.startswith("done"): continue                                    # damaged in the short form: not here
    hurt = [hurt[:at], hurt[:at] + hurt[at + 1:], hurt[:at] + R.choice("\"'\\{}[],:\n\0`>") + hurt[at:], hurt[:at] + R.choice("\"'\\{}[],:") + hurt[at + 1:]][how]
    text = "\n".join(map(brief, good)) + "\n" + hurt
    for cuts in ways(text, 1):
        got = tries(lambda: read(text, cuts))
        if isinstance(got, str) or got[0][:2] != good or not all(isinstance(x, dict) for x in got[0]) or [w for w in got[1] if w[0] != "not what it became"]: bad.append((text, got))
check("a damaged step never stops the reading, and never changes the steps before it", not bad, (len(bad), min(bad, key=lambda b: len(b[0])) if bad else ""))
bad = []
for _ in range(1500):
    text = "".join(R.choice(['"', "'", "\\", "}", "[", "]", ":", ",", "\n", " ", "do", '"do"', '{"do":', "click", "click 5", "set 5 ", 'type "', "```", "é", "🚣", "\0", "7", "null", LONG]) for _ in range(R.randint(1, 25)))
    for cuts in ways(text, 1):
        got = tries(lambda: read(text, cuts))
        if isinstance(got, str) or not all(isinstance(x, dict) for x in got[0]): bad.append((text, got))
check("pure nonsense is read without an error", not bad, (len(bad), min(bad, key=lambda b: len(b[0])) if bad else ""))
for wrong in ("click", "click five", "click 5 6", "click -5", "click 5.5", "click ²", "set 5", "set 5 \"a\" \"b\"", "type hello", "type \"a\" b", "key", "key press enter", "scroll left", "scroll down 5 6", "scroll to \"\"", "think hard", "think", "menu", "look here", "go example.com", "open Spotify",
              "tab x", "window \"a\"", "tab 3 \"a\" \"b\"", "point 5", "ask me", "done yes", "done \"a\" \"b\"", "done 5 maybe selected", "done shows a", "done [5", "banana 5", "", " ", "click \"\"", "click \" \"", "set \"\" \"a\"", "answer \"a"):
    got = tries(lambda: short(wrong)); check(f"no step: {wrong!r}", str(got).startswith(("ValueError", "JSONDecodeError")), got)
for wrong in ('click the row', 'set 5 "a" "b"', 'type hello there', '{"do": click the row}', '{"do":"set","id":5,"value":}', 'set "a"'):
    got = read("click 3\n" + wrong + "\nclick 7\n")[0]; check(f"unreadable, in its place between the others: {wrong}", len(got) == 3 and (got[0], got[2]) == (A, B) and got[1]["do"].startswith("unreadable " + wrong[:6]), got)
got = read("click " + "very " * 500 + "far\n")[0]; check("and of a long one only the beginning is kept", len(got) == 1 and len(got[0]["do"]) == len("unreadable ") + 80, got)

# ---- there and back ----
bad = [x for x in (step() for _ in range(1500)) if (lambda t: (json.loads(t) if t[0] == "{" else short(t)) != x)(brief(x))]; check("what is written the short way is read as the same step", not bad, bad[:2])
for x in (dict(do="click", id=5, why="x"), dict(do="menu", path=["a > b", "c"]), dict(do="menu", path=[" a"]), dict(do="key", keys="press it"), dict(do="scroll", way="left"), dict(do="click", name=" "), dict(do="done", expect=["Ada"], say="ok"), dict(do="think", needs="more"), dict(do="set", id="five", value="a"), dict(do="go", url=""), dict(do="new", n=1)):
    check(f"what the short form cannot say stays JSON: {json.dumps(x)}", brief(x)[0] == "{" and json.loads(brief(x)) == x, brief(x))
bad = []
for _ in range(1500):
    x = step(); text = json.dumps(x, ensure_ascii=False); end = len(text) - len(text.rstrip("]}"))
    if x["do"] == "done": x.pop("say"); text = json.dumps(x, ensure_ascii=False); end = 3
    for t in (text, text[:len(text) - R.randint(1, end)], text + R.choice(["}", "]}", "}}]"]), text + " and so on"):
        if tries(lambda: json.loads(mend(t))) != x: bad.append((t, mend(t)))
check("brackets that are missing at the end or too many", not bad, bad[:2])
for text, want in (("{'do': 'set', 'id': 5, 'value': \"it's\", 'add': True,}", dict(do="set", id=5, value="it's", add=True)), ("{do: 'x', a: null, b: false, c: [1, 2,]}", dict(do="x", a=None, b=False, c=[1, 2])), ("{'do': 'type', 'text': 'null, true: a'}", dict(do="type", text="null, true: a"))):
    check(f"almost JSON: {text}", loosely(text) == want, tries(lambda: loosely(text))); same("  and in an answer", "click 3\n" + text + "\nclick 7", [A, want, B])
check("nothing in it is run", str(tries(lambda: loosely("{'do': print('x')}"))).startswith("ValueError"))
check("a quoted text and what stands behind it", text_at('"a\\"b" c ') == ('a"b', "c") and text_at("“a”  c") == ("a", "c") and "Error" in str(tries(lambda: text_at("5 a"))))
check("a text as far as it goes: open, over, and with a slash that means itself", inside("abc") == ("abc", None) and inside('abc" x') == ("abc", 4) and inside('C:\\q\\d"') == ("C:\\q\\d", 7), (inside("abc"), inside('abc" x'), inside('C:\\q\\d"')))
check("instructions in one form or the other", (wording("a ⟦{x}¦y⟧ b\n⟦1\n2¦3⟧", True), wording("a ⟦{x}¦y⟧ b\n⟦1\n2¦3⟧", False)) == ("a y b\n3", "a {x} b\n1\n2"))

# ---- very long ones ----
want = [dict(do="click", id=n) for n in range(3000)]; text = "\n".join(brief(x) if x["id"] % 2 else json.dumps(x) for x in want); got = read(text, range(500, len(text), 500))[0]; check("three thousand steps, in their order", got == want, len(got))
big = "".join(f"{n}. Grüße, \"日本\" 🚣\n" for n in range(1000))
for x in (dict(do="type", text=big), dict(do="set", id=5, value=big, add=True)):
    for text in (brief(x), json.dumps(x)): got, wrong, n = read(text + "\nclick 3\n", range(701, len(text), 701)); check(f"a text of {len(big)} letters, typed as it comes: {text[:16]}", got == [x, A] and not wrong and n == 1, (len(got), wrong))
got = tries(lambda: read('{"do":' * 200 + "\n" + "click 3\n")[0]); check("brackets two hundred deep are one step that cannot be read", isinstance(got, list) and str(got[0]["do"]).startswith("unreadable"), got)
got = tries(lambda: read('{"do":' + "[" * 100000 + "\nclick 3\n")[0]); check("nor do a hundred thousand of them stop it", isinstance(got, list) and str(got[0]["do"]).startswith("unreadable") and got[1:] == [A], got)
got = tries(lambda: read('click 3\n{"do":{[')[0]); check("a list as a name neither", isinstance(got, list) and got[0] == A and str(got[1]["do"]).startswith("unreadable"), got)
lines = "A line of about forty letters stands here\n" * 200; text = 'answer "' + lines + '"\nclick 3'; began = time.process_time(); got = read(text, range(4, len(text), 4))[0]; took = time.process_time() - began
check("an answer of 200 lines in small pieces is no work", got == [dict(do="answer", say=lines), A] and took < 4, (took, len(got)))

print(f"{count} checks, " + ("all good" if not failed else f"{failed} failed")); sys.exit(bool(failed))
