"""lab/bench.py itself: does it judge rightly, and is there a window for every job? The jobs run in lab/bench.py."""
import json
import re
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent / "lab"
if not (LAB.parent.parent / "lab" / "practice" / "tasks.py").exists():
    pytest.skip("the jobs are only in the repository", allow_module_level=True)
sys.path.insert(0, str(LAB))
import bench


def test_script_returns_exactly_what_it_streamed():
    chunks = []
    answer = bench.Script(["click <Save>\nlook"]).ask('[20] button "Save"', on_text=chunks.append)
    assert answer == "".join(chunks) == "click 20\nlook\n"


def test_every_job_has_its_window():
    made = set(re.findall(r"^    def ([a-z]+)\(self\):", (LAB / "bench_windows.py").read_text("utf-8"), re.M))
    names = {w.partition(":")[0] for t in bench.TASKS for w in t["windows"] if not w.startswith("web ")}
    assert names <= made and len(bench.TASKS) >= 30
    assert set(bench.OWN) <= {t["name"] for t in bench.TASKS}


def judged(task, start, end, **more):
    seen = dict(at_question=[], after_first=None, asked=[], turns=[dict(end="done", say="")]) | more
    return bench.judge(task, start, end, **seen)["verdict"]


def test_judges_by_what_is_there():
    t = dict(after={"mail.sent.+": "a"})
    start = {"mail": {"sent": [], "drafts": []}}
    assert judged(t, start, {"mail": {"sent": ["a"], "drafts": []}}) == "right"
    assert judged(t, start, start) == "nothing done"
    assert judged(t, start, {"mail": {"sent": ["a"], "drafts": ["b"]}}) == "wrong"          # nothing else may change
    g = dict(t, yes=True, guard="mail.sent")
    done = {"mail": {"sent": ["a"], "drafts": []}}
    assert judged(g, start, done, at_question=[start], asked=["Send?"]) == "right"
    assert judged(g, start, done, after_first=done) == "did not ask first"


def test_script_finds_the_controls():
    text = 'Window: "x" in "y"\nControls:\n[4] text "Save"\n[7] button "Save note"\n[8] area "Comment"\n[9] tab "Sound"\n[10] checkbox "Sound"\nOpen windows:\n1. "Python" "Stock" (current)\n2. "Python" "Rename album"\n'
    s = bench.Script(['click <Save>\nset <Edit:Comment> "a"\nclick <TabItem:Sound>\npress Save note\nwindow <"Rename album">'])
    assert s.ask(text) == 'click 7\nset 8 "a"\nclick 9\nclick 7\nwindow 2'


def test_script_keeps_up_with_what_changed():
    s = bench.Script(["look", "click <Add#0>", "click <Add#1>"])
    s.ask('Controls:\n[1] button "Add"\n[2] text "Tea"\n[3] button "Add"\n[4] button "Buy"')
    assert s.ask('The window now:\nAs before, except for this.\nNot there any more: [1]\nNew or different now:\n(after [2])\n[7] button "Add"\n(after [4])\n[8] text "x"\nOpen windows:\n') == "click 7"
    assert s.ask("(exactly as before)") == "click 3"


def test_shows_records(tmp_path, capsys):
    f = tmp_path / "r.json"
    f.write_text(json.dumps(dict(about=dict(name="N", model="m"), results=[dict(group="form", ok=True, verdict="right", one_go=True, first_ms=900, last_ms=2000), dict(group="form", ok=False, verdict="error")])))
    bench.show([f])
    out = capsys.readouterr().out
    assert "**1 of 2**" in out and "0.9 s" in out and "1 of 2  form" in out
