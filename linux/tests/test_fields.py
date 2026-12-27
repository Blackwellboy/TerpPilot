"""One matching value cannot prove an explicit list of field assignments."""
import pytest

from fake import FakeBrain, FakeDesktop, FakeScreen, row
from terp import fields
from terp.pilot import Pilot


def goal(n, lead="Update the following fields"):
    return lead + ": " + ", ".join(f"Address {i} = v{i}" for i in range(n, 0, -1))


def screen(n, initial=""):
    return FakeScreen([row(i, "field", f"Address {i}", initial) for i in range(1, n + 1)])


def write(i):
    return {"do": "set", "id": i, "value": f"v{i}"}


def done(i):
    return {"do": "done", "expect": [{"id": i, "value": f"v{i}"}], "say": "All fields updated and sent."}


def pilot(s, *answers):
    b = FakeBrain(*answers)
    p = Pilot(FakeDesktop(s), None, lambda: b, lambda web: b)
    p._settle = lambda: None
    return p, b


@pytest.mark.parametrize("writes", [1, 3])
def test_shared_value_needs_every_distinct_field(writes):
    s = FakeScreen([row(i, "field", name) for i, name in enumerate(("Name", "Company", "City"), 1)])
    steps = [dict(write(i), value="Unknown") for i in range(1, writes + 1)]
    end = {"do": "done", "expect": [{"id": 1, "value": "Unknown"}], "say": "All three filled."}
    p, _ = pilot(s, [*steps, end], {"do": "fail", "say": "Can't finish."})
    out = p.run("Fill all three fields with Unknown")
    assert (out.status == "done") == (writes == 3)
    assert [r.value for r in s.rows] == ["Unknown"] * writes + [""] * (3 - writes)


@pytest.mark.parametrize("change", ["duplicate label", "wrong count", "wrong value"])
def test_shared_value_needs_the_exact_request(change):
    s = screen(2 if change == "wrong count" else 3)
    if change == "duplicate label":
        s.swap(3, label="ADDRESS 1")
    p, _ = pilot(s, dict(write(1), value="unknown" if change == "wrong value" else "Unknown"))
    assert p.run("Fill all 3 fields with Unknown").status != "done" and not s.did


@pytest.mark.parametrize("change", [None, "wrong", "unreadable", "different form", "replaced", "partial", "reappeared"])
def test_assignment_scroll_carries_only_a_verified_value_on_the_same_form(change):
    s = FakeScreen([row(1, "field", "Row 1", "v1"), row(16, "field", "Row 16")])
    if change == "wrong":
        s.swap(1, value="V1")
    if change == "unreadable":
        s.field_text = lambda r: None if r.id == 1 else r.value

    def scroll(s):
        s.rows = [s.row(16)]
        if change == "different form":
            s.title = "Other form"
        if change == "replaced":
            s.field_ref = lambda r: 99
        if change == "partial":
            s.partial = True

    def finish(_):
        if change == "reappeared":
            s.rows.append(row(1, "field", "Row 1", "Changed"))
        return done(16)

    s.on_scroll = scroll
    p, _ = pilot(s, [{"do": "scroll", "way": "down"}, {"do": "look"}], [write(16), {"do": "look"}], finish)
    out = p.run("Update the following fields: Row 1 = v1, Row 16 = v16")
    assert (out.status == "done") == (change is None)
    if change is None:
        assert s.did == ["scroll down", "set Row 16=v16"]
    if change in ("different form", "replaced", "partial"):
        assert s.did == ["scroll down"]


def test_a_newer_conflict_invalidates_an_earlier_scroll_receipt():
    s = FakeScreen([row(1, "field", "Row 1", "v1"), row(16, "field", "Row 16")])
    scroll = [{"do": "scroll", "way": "down"}, {"do": "look"}]

    def move(s):
        if len(s.did) == 1:
            s.swap(1, value="Changed")
        else:
            s.rows = [s.row(16)]

    s.on_scroll = move
    p, _ = pilot(s, scroll, scroll, [write(16), done(16)])
    assert p.run("Update the following fields: Row 1 = v1, Row 16 = v16").status == "unproven"


@pytest.mark.parametrize("indices", [(1, 2, 3), (10, 11, 12), (1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 12)])
def test_update_needs_every_requested_value(indices):
    s = screen(12)
    p, _ = pilot(s, [*map(write, indices), done(indices[-1])], {"do": "fail", "say": "Can't finish."})
    out = p.run(goal(12))
    assert out.status != "done" and "sent" not in out.say
    assert [r.id for r in s.rows if r.value] == list(indices)


@pytest.mark.parametrize("lead, count", [
    ("Update the following fields", 12), ("Please set these fields", 4),
    ("Edit the fields", 3), ("Fill the following fields", 6),
])
def test_assignment_list_can_continue_after_early_done(lead, count):
    s = screen(count)
    p, _ = pilot(s, [write(1), done(1)], *([write(i), {"do": "look"}] for i in range(2, count + 1)), done(count))
    out = p.run(goal(count, lead))
    assert out.status == "done" and "sent" not in out.say
    assert [r.value for r in s.rows] == [f"v{i}" for i in range(1, count + 1)]
    assert p.undo().status == "done" and not any(r.value for r in s.rows)


@pytest.mark.parametrize("change", [None, "missing", "wrong", "replaced", "unreadable", "late edit"])
def test_update_only_the_listed_populated_controls(change):
    s = screen(5, "existing")
    s.swap(1, value="v1")  # a match before the job requires no action
    s.set_field = lambda *args: pytest.fail("an update must keep the ordinary write path")

    def finish(_):
        if change == "wrong":
            s.swap(2, value="V2")
        if change == "replaced":
            s.field_ref = lambda r: 99 if r.id == 2 else r.id
        if change == "unreadable":
            s.field_text = lambda r: None if r.id == 2 else r.value
        if change == "late edit":
            def read(r):
                if r.id == 3:
                    s.swap(1, value="Changed while verifying")
                return r.value
            s.field_text = read
        return done(3)

    steps = [write(3)] if change == "missing" else [write(2), write(3)]
    p, _ = pilot(s, [*steps, {"do": "look"}], finish)
    out = p.run(goal(3))
    assert (out.status == "done") == (change is None)
    assert "sent" not in out.say and len(s.did) == len(steps)
    assert all(r.value == "existing" for r in s.rows[3:])
    if not change:
        assert p.undo().status == "done"
        assert [r.value for r in s.rows] == ["v1"] + ["existing"] * 4


@pytest.mark.parametrize("number, expected, accepted", [
    (15, "15", True), (0, "0", True), (1.5, "1.5", True),
    (15, "015", False), (1.5, "1.50", False), (True, "True", False), (None, "None", False),
])
def test_named_update_requires_the_exact_numeric_text(number, expected, accepted):
    s = screen(2, "old")
    p, _ = pilot(s, [dict(write(1), value=number), write(2), done(2)])
    out = p.run(goal(2).replace("v1", expected))
    if accepted:
        assert out.status == "done" and [r.value for r in s.rows] == [expected, "v2"]
        assert p.undo().status == "done" and all(r.value == "old" for r in s.rows)
    else:
        assert out.status == "unproven" and not s.did


@pytest.mark.parametrize("approve", [True, False])
def test_populated_assignments_continue_to_a_late_replacement_approval(approve):
    s = screen(13, "old")
    s.swap(9, value="draft" * 302)  # replacing over 1500 characters still needs a yes
    originals = [r.value for r in s.rows]
    p, b = pilot(s, *([write(i), {"do": "look"}] for i in range(1, 13)), done(12))
    asked = []
    p.approve = lambda question: asked.append(len(s.did)) or approve
    out = p.run(goal(12))
    assert out.status == ("done" if approve else "declined")
    assert "sent" not in out.say if approve else "Nothing was sent" in out.say
    assert "All fields updated and sent" not in out.say
    assert asked == [8] and len(b.asked) == (13 if approve else 9)
    count = 12 if approve else 8
    assert len(s.did) == count
    assert [r.value for r in s.rows] == [f"v{i}" for i in range(1, count + 1)] + originals[count:]
    assert out.undo and p.undo().status == "done" and [r.value for r in s.rows] == originals


@pytest.mark.parametrize("mode", ["already correct", "ignored", "stale readback", "repeat"])
def test_populated_assignments_only_distinct_verified_changes_buy_turns(mode):
    s = screen(12, "old")
    if mode == "already correct":
        for i in range(1, 12):
            s.swap(i, value=f"v{i}")
    elif mode == "ignored":
        s.set = lambda *args: None
    elif mode == "stale readback":
        s.field_text = lambda r: "old"  # row changed but the native read did not confirm it
    steps = ([write(1 if mode == "repeat" else i), {"do": "look"}] for i in range(1, 13))
    p, b = pilot(s, *steps, done(12))
    out = p.run(goal(12))
    assert out.status == "unproven" and s.row(12).value == "old"
    assert 0 < len(b.asked) <= (8 if mode == "repeat" else 7)
    if mode == "already correct":
        assert not s.did
    if mode == "repeat":
        assert s.did == ["set Address 1=v1"]


def test_repeated_assignment_leaves_a_newer_manual_edit_alone():
    s = screen(3, "old")
    def retry(_):
        s.swap(1, value="changed by hand")
        return [write(1), write(2), done(2)]
    p, _ = pilot(s, [write(1), {"do": "look"}], retry)
    assert p.run(goal(3)).status == "unproven"
    assert s.did == ["set Address 1=v1"] and s.row(1).value == "changed by hand"


@pytest.mark.parametrize("last", ["one\rtwo", "head\ntail", "draft" * 302 + "\r\ntail", "  two\t words  "],
                         ids=["CR", "LF", "long CRLF", "spaces and tab"])
def test_named_update_preflights_only_requested_originals(last):
    s = screen(4, "old")
    s.swap(3, value=last)
    s.swap(4, value="unrequested\noriginal")
    originals = [r.value for r in s.rows]
    p, _ = pilot(s, [write(1), write(2), write(3), done(3)])
    p.approve = lambda question: pytest.fail("unsafe originals must be caught before approval")
    out = p.run(goal(3))
    if "\r" in last or "\n" in last:
        assert out.status == "unproven" and not s.did and not out.undo
    else:
        assert out.status == "done" and [r.value for r in s.rows] == ["v1", "v2", "v3", originals[3]]
        assert out.undo and p.undo().status == "done"
    assert [r.value for r in s.rows] == originals


def test_a_verified_long_original_is_restored_after_the_replacement():
    s = screen(2, "old")
    original = "draft" * 302
    s.swap(1, value=original)
    p, _ = pilot(s, [write(1), write(2), done(2)])
    approvals = []
    p.approve = lambda question: approvals.append(question) or True
    assert p.run(goal(2)).status == "done" and len(approvals) == 1
    assert [r.value for r in s.rows] == ["v1", "v2"]
    assert p.undo().status == "done" and [r.value for r in s.rows] == [original, "old"]


def test_named_update_keeps_the_existing_replacement_approval():
    s = screen(3, "x" * 1510)
    p, _ = pilot(s, write(1))
    asked = []
    p.approve = lambda question: asked.append(question) or False
    assert p.run(goal(3)).status == "declined"
    assert len(asked) == 1 and not s.did


@pytest.mark.parametrize("ending", [
    {"do": "open", "app": "calculator"}, {"do": "go", "url": "https://example.org/"},
    {"do": "window", "window": 2}, {"do": "answer"}, {"do": "think"},
])
@pytest.mark.parametrize("complete", [False, True])
def test_update_proves_all_fields_before_an_alternate_ending(ending, complete):
    s = screen(3, "old")
    steps = [write(i) for i in range(1, 4 if complete else 2)]
    p, b = pilot(s, [*steps, dict(ending, say="All updated and sent.")], done(1))
    p.desktop.others["calculator"] = FakeScreen(key=2)
    out = p.run(goal(3))
    assert not p.desktop.did and p.desktop.current() is s
    assert out.status == ("done" if complete else "unproven") and len(b.asked) == 1
    assert "sent" not in out.say and not out.voice
    assert [r.value for r in s.rows] == (["v1", "v2", "v3"] if complete else ["v1", "old", "old"])


@pytest.mark.parametrize("change", ["complete", "missing", "late edit", "unreadable", "private"])
def test_update_can_prove_the_whole_list_when_the_last_check_already_held(change):
    s = screen(3, "old")
    s.swap(3, value="v3")
    def finish(_):
        if change == "late edit":
            s.swap(1, value="different")
        if change == "unreadable":
            s.field_text = lambda r: None
        if change == "private":
            s.swap(1, secret=True)
        return done(3)
    steps = [write(1)] if change == "missing" else [write(1), write(2)]
    p, b = pilot(s, [*steps, {"do": "look"}], finish, done(3))
    out = p.run(goal(3))
    assert out.status == ("done" if change == "complete" else "unproven")
    assert "sent" not in out.say and len(b.asked) == 2
    assert len(s.did) == len(steps)
    if change == "complete":
        assert out.say == "I verified 3 requested fields." and p.undo().status == "done"
        assert [r.value for r in s.rows] == ["old", "old", "v3"]


@pytest.mark.parametrize("step", [
    write(4), dict(write(1), value="wrong"), dict(write(1), add=True),
    {"do": "click", "id": 5}, {"do": "watch", "shows": "Saved"},
])
def test_named_update_does_not_grant_unrelated_actions(step):
    s = screen(4, "old")
    s.rows.append(row(5, "button", "Next"))
    p, _ = pilot(s, [step, done(1)])
    p.PROOF = (0, 0)
    out = p.run(goal(3))
    assert out.status == "unproven" and not s.did and not p.ran and "sent" not in out.say


def test_named_update_requires_readable_values_before_writing():
    s = screen(3, "old")
    s.field_text = lambda r: None if r.id == 3 else r.value
    p, _ = pilot(s, [write(1), done(1)])
    out = p.run(goal(3))
    assert out.status == "unproven" and not s.did


def test_navigation_after_a_named_update_still_works():
    s = screen(3, "old")
    p, _ = pilot(s, [write(1), write(2), write(3), done(1)],
                 {"do": "open", "app": "calculator", "say": "Opened."})
    p.desktop.others["calculator"] = FakeScreen(key=2)
    assert p.run(goal(3)).status == "done" and not p.desktop.did
    out = p.run("Show me my calculator.")
    assert out.status == "done" and p.desktop.did == ["open calculator"]


@pytest.mark.parametrize("request_text", [
    goal(3).replace("Address 1", "Address 2"), goal(3).replace("Address 1", "Unknown"),
    goal(3, "Update all fields"), goal(3, "Set 4 fields"), goal(3) + " then submit",
])
def test_ambiguous_assignment_list_asks_before_editing(request_text):
    s = screen(4)
    p, b = pilot(s, write(1))
    assert p.run(request_text).status == "ask" and not s.did and not b.asked


@pytest.mark.parametrize("request_text", [
    "Type " + goal(12), "Explain how to " + goal(12), goal(12, "Update this document"),
    "Update the fields in the database", "Set the volume to 12",
])
def test_assignment_mentions_and_other_tasks_never_become_a_form(request_text):
    s = screen(12)
    s.rows.append(row(13, "text", goal(12)))
    assert not fields.explicit(request_text, s)
    assert fields.Form.start(request_text, s, lambda *_: False) is None
