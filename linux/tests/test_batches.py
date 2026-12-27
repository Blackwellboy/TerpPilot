"""A fresh counter can show progress without proving that the whole batch finished."""
import pytest

from fake import FakeBrain, FakeDesktop, FakeScreen, row
from terp.pilot import Pilot


GOAL = "Render all 12 layers"
CLICK = {"do": "click", "id": 1}
LOOK = {"do": "look"}


def done(label=None):
    return {"do": "done", "say": "Finished.", "expect": [{"shows": label} if label else {"changed": 0}]}


def run(plan, label, goal=GOAL, stop_at=None, button="Adjust", controls=None):
    screen = FakeScreen([row(1, "button", button), row(2, "text", label(0))], title="Rendering")
    brain = FakeBrain(*plan)
    pilot = Pilot(FakeDesktop(screen), None, lambda: brain, lambda web: brain, reflex=None)
    pilot._settle = lambda: None  # The fake swaps the row synchronously.

    def progress(s, button):
        n = len(s.pressed)
        s.swap(2, label=label(n))
        if n == stop_at:
            pilot.halt()

    screen.on_press = progress
    result = pilot.run(goal)
    if controls is not None:
        controls.extend(brain.asked)
    return result, len(screen.pressed), len(brain.asked)


@pytest.mark.parametrize("initial, partial", [
    ("Rendered layers 0/12", "Rendered layers 3/12"),
    ("Rendered layer 0 of 12", "Rendered layer 3 of 12"),
    ("Ready", "Rendered layers 3/12"),
    ("Rendered layers 0/12", "Rendered layers 12/18"),
])
def test_true_partial_check_cannot_finish_the_batch(initial, partial):
    result, presses, _ = run([[CLICK, LOOK], done(partial)], lambda n: partial if n else initial)
    assert presses == 1 and result.status != "done" and "Finished." not in result.say


def test_click_and_changed_in_one_reply_need_the_final_count():
    labels = ["Rendered layers 0/12", "Rendered layers 1/12", "Rendered layers 12/12"]
    result, presses, calls = run([[CLICK, done()], [CLICK, done(labels[-1])]], labels.__getitem__)
    assert result.status == "done" and presses == calls == 2


def test_a_jump_is_not_permission_for_another_press():
    labels = ["Rendered layers 0/12", "Rendered layers 3/12", "Rendered layers 12/12"]
    result, presses, calls = run([[CLICK, done()], [CLICK, done(labels[-1])]], labels.__getitem__)
    assert result.status == "unproven" and presses == calls == 1


def test_one_verified_layer_per_reply_can_finish_a_long_batch():
    label = lambda n: f"Rendered layers {n}/18"
    plan = [[CLICK, LOOK]] * 18 + [done(label(18))]
    prompts = []
    result, presses, calls = run(plan, label, "Render all 18 layers", controls=prompts)
    assert result.status == "done" and presses == 18 and calls == 19
    for n in (8, 16):
        assert "Render all 18 layers" in prompts[n] and label(n) in prompts[n]


def test_a_single_reply_cannot_overrun_a_visible_total():
    label = lambda n: f"Rendered layer {11+n} of 12"
    result, presses, _ = run([[CLICK, CLICK, LOOK], done(label(1))], label)
    assert result.status == "done" and presses == 1


def test_a_counter_does_not_authorize_a_different_control():
    label = lambda n: f"Rendered layer {n} of 12"
    result, presses, _ = run([[CLICK, done()], [CLICK, LOOK]], label, button="Publish")
    assert result.status != "done" and presses <= 1


@pytest.mark.parametrize("period", [1, 4])
def test_stalled_or_repeated_counts_run_out_of_turns(period):
    plan = [[CLICK, LOOK]] * 48
    result, presses, calls = run(plan, lambda n: f"Rendered layers {n % period}/12")
    assert result.status == "unproven" and 0 < presses <= calls < len(plan)


def test_stop_interrupts_a_progressing_batch():
    result, presses, calls = run([[CLICK, LOOK]] * 12, lambda n: f"Rendered layers {n}/12", stop_at=4)
    assert result.status == "stopped" and presses == calls == 4


@pytest.mark.parametrize("goal, unit", [
    (GOAL, "frames"),
    ('Search for "Render all 12 layers"', "layers"),
    ('Type "Render all 12 layers"', "layers"),
])
def test_unrelated_counters_do_not_override_ordinary_checks(goal, unit):
    label = lambda n: f"Rendered {unit} {n}/12"
    result, presses, _ = run([[CLICK, done(label(1))]], label, goal)
    assert result.status == "done" and presses == 1
