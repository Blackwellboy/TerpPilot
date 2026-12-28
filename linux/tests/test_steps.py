"""What a model writes, read as steps. Ported from mac/Tests/TerpCoreTests/StepsTests.swift."""
import json
import threading

import fake  # noqa: F401  puts linux/ on the path
import pytest

from terp.steps import Broken, Flow, Steps, brief, short


def steps(text, n=7, pour=False, key=False):
    out = []
    s = Steps(out.append, pour)
    for i in range(0, len(text), n):
        s.add(text[i:i + n])
    s.end()
    return ["bad" if a.act.startswith("unreadable") else dict(a) for a in out]


ONE, TWO = '{"do":"click","id":1}', '{"do":"click","id":2}'
BOTH = [json.loads(ONE), json.loads(TWO)]
ANY = [1, 5, 1000]


@pytest.mark.parametrize("n", ANY)
@pytest.mark.parametrize("t", [
    f"{ONE}\n{TWO}", f"{ONE}{TWO}", f"Sure! {ONE} and then {TWO}", f"```json\n{ONE}\n{TWO}\n```", f"[{ONE}, {TWO}]", f"[\n  {ONE},\n  {TWO}\n]", f'{{"steps":[{ONE},{TWO}]}}',
    '{\n  "do": "click",\n  "id": 1\n}\n{\n  "do": "click"\n  ,"id": 2\n}', f"- {ONE}\r\n- {TWO}\r\n", "{'do':'click','id':1}\n{do:\"click\",id:2,}", f'{{"do":"click","id":1\n{TWO}', f"{ONE}}}\n{TWO}]",
    f"Use {{curly}} ones. {ONE}\n{TWO}", "click 1\nclick 2\n", f"click 1\n{TWO}", "```\nclick 1\nclick [2]\n```", f"{ONE}\nclick 2\n", "- click 1\n- click 2\n",
])
def test_any_shape(t, n):
    assert steps(t, n) == BOTH


@pytest.mark.parametrize("n", [1, 1000])
@pytest.mark.parametrize("t", ['{"do":"click" "id":1}', "{do click 1}", '{"thought":"first the row"}', '{"do":"set","id":1,"value":"hel}', "{}", '{"do":"click","id":}', "click the first row", 'set 3 "a" "b"', "set 3 hello"])
def test_nothing_runs_after_what_cannot_be_read(t, n):
    assert steps(f"{t}\n{TWO}\n{ONE}", n)[0] == "bad"
    assert len(steps(f"{t}\n{TWO}", n)) == 1


@pytest.mark.parametrize("t", ['{"do":"click","id":1', '{"do":"set","id":1,"value":"Dear', '{"do":"set","id":1,"value":"Dear"', '{"do":"menu","path":["File"', '{"do":"drag","path":[[1,2],[3,4]', '{"do":"drag","from":[1,2]', '{"do":"cl',
                               "click 1", "menu File > Save", 'set 1 "Dear', "key ctrl+s", "window 1"])
def test_cut_off(t):
    assert steps(t) == ["bad"]


@pytest.mark.parametrize("t, step", [("window 2", {"do": "window", "window": 2}), ("click 12", {"do": "click", "id": 12}), ("menu File > Save", {"do": "menu", "path": ["File", "Save"]}), ('set 1 "Dear', "bad")])
def test_the_last_line_of_a_whole_answer_needs_no_line_break(t, step):
    """The brain said that it was done, so "click 12" is no half of "click 123". A quote that never ends stays unreadable."""
    out = []
    s = Steps(out.append)
    s.add(t)
    s.end(True)
    assert ["bad" if a.act.startswith("unreadable") else dict(a) for a in out] == [step]


def test_cut_off_but_harmless():
    assert steps('{"do":"done","say":"Sent"') == [{"do": "done", "say": "Sent"}]
    assert steps('done shows "x" "Sent"') == [{"do": "done", "expect": [{"shows": "x"}], "say": "Sent"}]
    assert steps("look") == [{"do": "look"}] and steps('open "Files" "Here"') == [{"do": "open", "app": "Files", "say": "Here"}]


@pytest.mark.parametrize("t", ['{"do":"done","expect":["shows":"x"]}', '{"do":"done","expect":[{"shows":"x"]}', '{"do":"done","expect":[{"shows":"x"}}]}', '{"do":"done","expect":[{"shows":"x"}]'])
def test_slips(t):
    assert steps(t) == [{"do": "done", "expect": [{"shows": "x"}]}]


def test_two_checks():
    assert steps('{"do":"done","expect":["shows":"x","shows":"y"]}') == [{"do": "done", "expect": [{"shows": "x"}, {"shows": "y"}]}]


def test_brackets_and_lines_in_words():
    t = r'{"do":"set","id":1,"value":"a } \" ] {\"do\":\"click\",\"id\":9}"}'
    assert steps(t, 1) == [{"do": "set", "id": 1, "value": 'a } " ] {"do":"click","id":9}'}]
    assert steps('{"do":"type","text":"a\nb"}') == [{"do": "type", "text": "a\nb"}] == steps('type "a\nb"\n', 1)


def test_at_once():
    n = []
    Steps(n.append).add(ONE)
    assert len(n) == 1


def test_cut_anywhere():
    """Wherever an answer breaks off, nothing runs that was not in the whole of it."""
    all_ = ['{"do":"click","id":12}', r'{"do":"set","id":3,"value":"Dear Ada, \"hi\" {x} [1]"}', '{"do":"menu","path":["File","Save As…"]}', '{"do":"drag","from":[1,2],"to":[33,44]}', '{"do":"key","keys":"ctrl+s"}']
    brief_ = ["click 12", r'set 3 "Dear Ada, \"hi\" {x} [1]"', "menu File > Save As…", '{"do":"drag","from":[1,2],"to":[33,44]}', "key ctrl+s"]
    for text in ["\n".join(all_), "Sure: " + " ".join(all_), "[" + ",\n".join(all_) + "]", "\n".join(all_).replace(',"', ',\n  "'), "\n".join(brief_) + "\n"]:
        whole = steps(text, 1000)
        assert len(whole) == 5 and whole == [json.loads(a) for a in all_]
        for n in range(len(text) + 1):
            got = steps(text[:n], 1000)
            good = got[:-1] if got and got[-1] == "bad" else got
            assert good == whole[:len(good)], text[:n]


def test_short_form():
    assert short('set 3 = "a"') == {"do": "set", "id": 3, "value": "a"} and short('add 3 "b"') == {"do": "set", "id": 3, "value": "b", "add": True}
    assert short('done shows "Ada", 13 selected "Added."') == {"do": "done", "expect": [{"shows": "Ada"}, {"id": 13, "selected": True}], "say": "Added."}
    assert short("menu File > Export as PDF…") == {"do": "menu", "path": ["File", "Export as PDF…"]} and short("think window") == {"do": "think", "needs": "window"}
    for s in ['{"do":"click","id":5}', '{"do":"set","id":5,"value":"a\\nb","add":true}', '{"do":"menu","path":["File","Save"]}', '{"do":"go","url":"https://a.example","say":"Here."}', '{"do":"pc","act":"mute"}', '{"do":"key","keys":"ctrl+s"}', '{"do":"menu","path":["A > B","C"]}']:
        assert steps(brief(json.loads(s)) + "\n") == [json.loads(s)]
    assert brief({"do": "click", "id": 5}) == "click 5" and brief({"do": "pc", "act": "mute"}).startswith("{")


LONG = 'Dear Ada, \\"the\\" door is stuck again.\\nCould somebody come and look at it on Monday? I would be glad to be there. \\ud83d\\ude00 Yours, Brook'
SAID = json.loads(f'"{LONG}"')


@pytest.mark.parametrize("n", [1, 7])
@pytest.mark.parametrize("before,behind,add", [('{"do":"set","id":5,"value":"', '"}', False), ('{"do":"set","id":5,"value":"', '", "add": true}', True), ('set 5 "', '"', False), ('add 5 "', '"', True), ('{"do":"type","text":"', '"}', None)])
def test_a_long_text_comes_in_as_it_is_written(before, behind, add, n):
    out = []
    s = Steps(out.append, pour=True)
    text = before + LONG + behind + "\n" + ONE
    half = len(before) + 80
    for i in range(0, half, n):
        s.add(text[i:min(i + n, half)])
    assert len(out) == 1                                    # it is there before it is finished
    flow = out[0].get("value") or out[0]["text"]
    got = []
    t = threading.Thread(target=lambda: got.extend(flow.pieces()))
    t.start()
    for i in range(half, len(text), n):
        s.add(text[i:i + n])
    s.end()
    t.join(2)
    assert "".join(got) == SAID and len(got) > 1 and out[1] == BOTH[0]
    assert "late" not in out[0] and (add is None or out[0].get("add", False) == add)


@pytest.mark.parametrize("behind", ["", '"', '", "ad', "\n" + TWO + "\n" + ONE])
def test_a_long_text_that_breaks_off(behind):
    for end in ("end", "cut"):
        out = []
        s = Steps(out.append, pour=True)
        for c in '{"do":"set","id":5,"value":"' + LONG + behind:
            s.add(c)
        getattr(s, end)()
        assert len(out) == 1
        with pytest.raises(Broken):
            out[0]["value"].whole()
        assert "{" not in out[0]["value"].text


def test_a_flow_can_be_left():
    f = Flow("x")

    def no():
        raise KeyError
    with pytest.raises(KeyError):
        f.whole(no)
