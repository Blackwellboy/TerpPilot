"""A planner's first guess must not choose between editable fields."""
import pytest

from fake import FakeScreen, FakeServices, row
from test_pilot import DONE, SET, make


@pytest.mark.parametrize("goal", ["Set Music volume to 24", "Put 24 in Music volume"])
def test_an_old_amount_cannot_replace_a_fresh_number(goal):
    s = FakeScreen([row(1, "field", "Music volume", "7")])
    p, _ = make(s, [SET(1, "40"), DONE({"id": 1, "value": "40"})])
    out = p.run(goal, talk=["user: Set volume to 40", "terp: Which volume?"])
    assert not s.did and out.status == "ask"


@pytest.mark.parametrize("values,allowed", [(("40", "20"), True), (("20", "40"), False)])
def test_paired_numeric_values_stay_with_their_fields(values, allowed):
    s = FakeScreen([row(1, "field", "Music volume", "7"), row(2, "field", "Voice volume", "8")])
    services = FakeServices()
    p, _ = make(s, [SET(1, values[0]), SET(2, values[1]), DONE({"id": 2, "value": values[1]})],
                words=True, services=services)
    out = p.run("Set Music volume to 40 and Voice volume to 20")
    assert not services.did
    assert out.status == ("done" if allowed else "ask")
    assert [r.value for r in s.rows] == (["40", "20"] if allowed else ["7", "8"])


def test_volume_in_a_title_is_text():
    s = FakeScreen([row(1, "field", "Title", ""), row(2, "field", "Voice volume", "7")])
    p, _ = make(s, [SET(1, "Volume 40"), DONE({"id": 1, "value": "Volume 40"})], words=True)
    result = p.run("Set title to Volume 40")
    assert result.status == "done" and s.did == ["set Title=Volume 40"]


@pytest.mark.parametrize("labels,goal,chosen,allowed", [
    (["Music volume", "Voice volume"], "Set the volume to 40", 1, False),
    (["Voice volume", "Music volume"], "Set volume to 40", 1, False),
    (["Voice volume", "Music volume"], "Set Music volume to 40", 1, False),
    (["Text size"], "Set microphone volume to 40", 1, False),
    (["Volume", "Text size"], "Set volume to 40", 1, True),
    (["Voice volume", "Music volume"], "Set Music volume to 40", 2, True),
    (["Music volume", "Voice volume"], "Set Voice volume to 40", 2, True),
    (["Music volume", "Voice volume"], "Set Music volume to 40, don't change Voice volume", 2, False),
])
def test_planned_number(labels, goal, chosen, allowed):
    s = FakeScreen([row(i, "field", name, "7") for i, name in enumerate(labels, 1)])
    p, _ = make(s, [SET(chosen, "40"), DONE({"id": chosen, "value": "40"})])
    result = p.run(goal)
    assert [r.value for r in s.rows] == ["40" if allowed and i == chosen else "7" for i in range(1, len(labels) + 1)]
    assert result.status == ("done" if allowed else "ask")
    if not allowed:
        assert not s.did


@pytest.mark.parametrize("goal", ["Set the system volume to 40", "Put computer volume at 40"])
def test_system_volume_shortcut(goal):
    s = FakeScreen([row(1, "field", "Music volume", "7"), row(2, "field", "Voice volume", "8")])
    services = FakeServices()
    p, _ = make(s, words=True, services=services)
    result = p.run(goal)
    assert result.status == "done"
    assert not s.did and len(services.did) == 1
    action, = services.did
    assert action.act == "pc" and action.get("act") == "volume" and action.get("to") == 40

@pytest.mark.parametrize("labels,goal,chosen,allowed", [
    (["Shipping Distance (km)", "Shipping Distance (mi)"], "Change Shipping Distance to 12.5.", 1, False),
    (["Batch Yield (%)", "Batch Yield (kg)"], "Set the Batch Yield (%) to 12.5.", 1, True),
    (["Batch Yield (%)", "Batch Yield (kg)"], "Set the Batch Yield (%) to 12.5.", 2, False),
    (["Café count", "Cafe count"], "Set Café count to 12.5", 2, False),
    (["Café count", "Cafe count"], "Set Café count to 12.5", 1, True),
    (["注文数", "注文数（税込）"], "Set 注文数（税込） to 12.5", 2, True),
    (["Ctrl+Z undo limit", "Shift+Enter"], "Set the Ctrl+Z undo limit to 12.5", 1, True),
    (["Background opacity (%)", "Text size"], "Change background opacity to 12.5%.", 1, True),
    (["Gain 2", "Gain 12"], "Set Gain 2 to 12.5", 2, False),
    (["Music volume", "Voice volume"], "Set Voice volume to 12.5", 1, False),
])
def test_named_number_controls(labels, goal, chosen, allowed):
    s = FakeScreen([row(i, "field", name, "7") for i, name in enumerate(labels, 1)])
    p, _ = make(s, [SET(chosen, "12.5"), DONE({"id": chosen, "value": "12.5"})], words=True)
    result = p.run(goal)
    assert result.status == ("done" if allowed else "ask")
    assert s.did == ([f"set {labels[chosen - 1]}=12.5"] if allowed else [])


@pytest.mark.parametrize("reply,chosen,allowed", [("Music", 1, True), ("Voice volume", 1, False),
                                                   ("Voice volume", 2, True), ("volume", 2, False)])
def test_named_number_answer(reply, chosen, allowed):
    s = FakeScreen([row(1, "field", "Music volume"), row(2, "field", "Voice volume")])
    p, _ = make(s, {"do": "ask", "say": "Which volume?"}, [SET(chosen, "40"), DONE({"id": chosen, "value": "40"})])
    goal = "Set volume to 40"
    assert p.run(goal).status == "ask"
    result = p.run(reply, talk=["user: " + goal, "terp: Which volume?"])
    assert result.status == ("done" if allowed else "ask")
    assert len(s.did) == int(allowed)


def test_duplicate_appears_while_planning():
    s = FakeScreen([row(1, "field", "Music volume")])

    def change(_):
        s.on_read = lambda screen: setattr(screen, "rows", [row(1, "field", "Music volume"), row(2, "field", "Voice volume")])
        return [SET(1, "40"), DONE({"id": 1, "value": "40"})]

    p, _ = make(s, change)
    assert p.run("Set volume to 40").status == "ask"
    assert not s.did


def test_number_cannot_be_typed_into_an_unrelated_control():
    s = FakeScreen([row(1, "field", "Music volume"), row(2, "field", "Voice volume")])
    s.at = 2
    p, _ = make(s, [{"do": "type", "text": "40"}, DONE()])
    assert p.run("Set Music volume to 40").status == "ask"
    assert not s.did

def test_number_rechecks_after_highlight():
    s = FakeScreen([row(1, "field", "Music volume", "7")])
    p, _ = make(s, [SET(1, "40"), DONE({"id": 1, "value": "40"})])

    def changed(what, **more):
        if what == "touch":
            s.swap(1, label="Voice volume")

    p.emit = changed
    assert p.run("Set Music volume to 40").status == "ask"
    assert not s.did


def test_named_volume_is_not_the_system_volume():
    s = FakeScreen([row(1, "field", "Text size", "7")])
    services = FakeServices()
    p, _ = make(s, [{"do": "pc", "act": "volume", "to": 40}, DONE()], words=True, services=services)
    assert p.run("Set microphone volume to 40").status == "ask"
    assert not s.did and not services.did


def test_unrelated_new_task_after_a_question():
    s = FakeScreen([row(1, "field", "Message")])
    p, _ = make(s, {"do": "ask", "say": "Which volume?"}, [SET(1, "hello"), DONE({"id": 1, "value": "hello"})])
    assert p.run("Set volume to 40").status == "ask"
    result = p.run("Write hello in Message", talk=["user: Set volume to 40", "terp: Which volume?"])
    assert result.status == "done" and s.rows[0].value == "hello"

@pytest.mark.parametrize("words", [True, False], ids=["shortcut", "planner"])
@pytest.mark.parametrize("goal", ["Set volume to 40", "Set the volume to 40", "Put volume at 40", "Make volume 40"])
@pytest.mark.parametrize("names", [("Music volume", "Voice volume"), ("Voice volume", "Music volume")])
def test_generic_volume_never_falls_through_to_the_system(words, goal, names):
    s = FakeScreen([row(1, "slider", names[0], "7"), row(2, "field", names[1], "8")])
    services = FakeServices()
    p, brain = make(s, [{"do": "pc", "act": "volume", "to": 40}, DONE()], words=words, services=services)
    assert p.run(goal, quick=True) is None
    assert not services.did and not s.did
    result = p.run(goal)
    assert result.status == "ask" and "volume" in result.say.lower()
    assert not s.did and not services.did
    if words and not goal.startswith("Make"):
        assert not brain.asked


@pytest.mark.parametrize("goal", ["Make the volume 40", "Put the volume to 40", "Put 40 in the volume field"])
def test_make_and_put_also_need_one_field(goal):
    s = FakeScreen([row(1, "field", "Music volume"), row(2, "field", "Voice volume")])
    p, _ = make(s, [SET(1, "40"), DONE({"id": 1, "value": "40"})])
    assert p.run(goal).status == "ask" and not s.did


def test_volume_with_no_matching_fields_stays_a_shortcut():
    s = FakeScreen([row(1, "text", "Volume"), row(2, "field", "Text size")])
    services = FakeServices()
    p, brain = make(s, words=True, services=services)
    assert p.run("Set volume to 40").status == "done"
    assert len(services.did) == 1 and services.did[0].get("act") == "volume"
    assert not s.did and not brain.asked


def test_one_volume_field_can_be_changed_by_name():
    s = FakeScreen([row(1, "field", "Music volume", "7"), row(2, "field", "Text size")])
    services = FakeServices()
    p, _ = make(s, [SET(1, "40"), DONE({"id": 1, "value": "40"})], words=True, services=services)
    result = p.run("Set volume to 40")
    assert result.status == "done" and s.did == ["set Music volume=40"] and not services.did

@pytest.mark.parametrize("reply,route", [("system volume", "pc"), ("Voice volume", "field"), ("Voice volume", "pc")])
def test_volume_question_keeps_the_destination(reply, route):
    s = FakeScreen([row(1, "field", "Music volume", "7"), row(2, "field", "Voice volume", "8")])
    services = FakeServices()
    answer = [SET(2, "40"), DONE({"id": 2, "value": "40"})] if route == "field" else [{"do": "pc", "act": "volume", "to": 40}, DONE()]
    p, _ = make(s, answer, words=True, services=services)
    q = p.run("Set the volume to 40")
    assert q.status == "ask" and not s.did and not services.did
    result = p.run(reply, talk=["user: Set the volume to 40", "terp: " + q.say])
    if reply == "system volume":
        assert len(services.did) == 1 and not s.did
    elif route == "field":
        assert s.did == ["set Voice volume=40"] and not services.did
    else:
        assert result.status == "ask" and not services.did and not s.did


@pytest.mark.parametrize("reply,chosen", [("Voice volume", 2), ("Music", 1), ("Voice volume", 1), ("system volume", None)])
@pytest.mark.parametrize("stop", ["idle", "active"])
def test_stop_cancels_a_volume_edit(reply, chosen, stop):
    from types import SimpleNamespace
    from terp.app import Assistant, Next

    s = FakeScreen([row(1, "field", "Music volume", "7"), row(2, "field", "Voice volume", "8")])
    services = FakeServices()
    stale = SET(chosen, "40") if chosen else {"do": "pc", "act": "volume", "to": 40}
    p, brain = make(s, [stale, DONE()], words=True, services=services)
    q = p.run("Set the volume to 40")
    assert q.status == "ask" and not s.did and not services.did
    assistant = Assistant(SimpleNamespace(pilot=p, settings={}, services=None, voice=None, later=lambda fn: fn(), hush=lambda: None))
    assistant.talk_ = ["user: Set the volume to 40", "terp: " + q.say]
    if stop == "active":
        assistant.job = Next("Voice volume")
    assistant._stop()
    talk = assistant.talk_
    assert p.run(reply, quick=True, talk=talk) is None
    result = p.run(reply, talk=talk)
    assert not services.did and not s.did and result.status == "ask"
    assert "cancelled" in result.say
    brain.answers[:] = [[stale, DONE()]]
    assert p.run(reply, talk=talk).status == "ask" and not s.did and not services.did
    brain.answers[:] = [[SET(2, "25"), DONE({"id": 2, "value": "25"})]]
    assert p.run("Set Voice volume to 25", talk=talk).status == "done"
    assert s.did == ["set Voice volume=25"] and not services.did
