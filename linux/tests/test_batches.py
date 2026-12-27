"""A fresh counter can show progress without proving that the whole batch finished."""
import pytest

from fake import FakeBrain, FakeDesktop, FakeScreen, FakeSight, Rect, row
from terp.pilot import Pilot


GOAL = "Render all 12 layers"
CLICK = {"do": "click", "id": 1}
LOOK = {"do": "look"}


def done(label=None):
    return {"do": "done", "say": "Finished.", "expect": [{"shows": label} if label else {"changed": 0}]}


def run(plan, label, goal=GOAL, stop_at=None, button="Adjust", controls=None, on_touch=None):
    screen = FakeScreen([row(1, "button", button), row(2, "text", label(0))], title="Rendering")
    brain = FakeBrain(*plan)
    desktop = FakeDesktop(screen)

    def emit(kind, **details):
        if kind == "touch" and on_touch:
            on_touch(screen, desktop)

    pilot = Pilot(desktop, None, lambda: brain, lambda web: brain, reflex=None, emit=emit)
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


@pytest.mark.parametrize("initial, report, status", [
    ("Ready", "Rendered 4 of 12 layers", "unproven"),
    ("Rendered layer 2", "Rendered 12 of 12 layers", "done"),
])
def test_layer_count_before_unit_uses_the_visible_total(initial, report, status):
    result, presses, _ = run([[CLICK, done(report)]], lambda n: report if n else initial)
    assert presses == 1 and result.status == status
    if status == "unproven":
        assert "Finished." not in result.say


@pytest.mark.parametrize("source", ["rendering", "chat", "reused"])
def test_batch_completion_must_come_from_the_original_counter(source):
    final = "Rendered layer 12"
    screen = FakeScreen([
        row(1, "button", "Adjust"),
        row(2, "text", "Rendered layer 11", hint="Rendering", frame=Rect(10, 70, 180, 24)),
        row(3, "text", "Hello", hint="Chat", frame=Rect(580, 510, 180, 24)),
    ], title="Rendering")
    identities = {1: ("bus", "adjust"), 2: ("bus", "counter"), 3: ("bus", "chat")}
    screen.row_identity = identities.get

    def update(s, button):
        if source == "chat":
            s.rows = [r for r in s.rows if r.id != 2]
            del identities[2]
            s.swap(3, label=final)
        else:
            if source == "reused":
                identities[2] = identities[3]
            s.swap(2, label=final)

    screen.on_press = update
    brain = FakeBrain([CLICK, done(final)])
    pilot = Pilot(FakeDesktop(screen), None, lambda: brain, lambda web: brain, reflex=None)
    pilot._settle = lambda: None
    result = pilot.run(GOAL)
    assert screen.pressed == [1]
    if source != "rendering":
        assert result.status == "unproven" and "Finished." not in result.say
    else:
        assert result.status == "done"


@pytest.mark.parametrize("source", ["rendering", "chat"])
def test_chat_cannot_supply_the_first_render_count(source):
    final = "Rendered layer 12"
    screen = FakeScreen([
        row(1, "button", "Adjust"),
        row(2, "text", "Ready", hint="Rendering", frame=Rect(10, 70, 180, 24)),
        row(3, "text", "Hello", hint="Chat", frame=Rect(580, 510, 180, 24)),
    ], title="Rendering")
    screen.row_identity = {1: ("bus", "adjust"), 2: ("bus", "counter"), 3: ("bus", "chat")}.get

    def update(s, button):
        if source == "chat":
            s.swap(2, label="Saving preview")
            s.swap(3, label=final)
        else:
            s.swap(2, label=final)

    screen.on_press = update
    brain = FakeBrain([CLICK, done(final)])
    pilot = Pilot(FakeDesktop(screen), None, lambda: brain, lambda web: brain, reflex=None)
    pilot._settle = lambda: None
    result = pilot.run(GOAL)
    assert screen.pressed == [1]
    if source == "chat":
        assert result.status == "unproven" and "Finished." not in result.say
    else:
        assert result.status == "done"


@pytest.mark.parametrize("label", ["Rendered layers 3/12", "Rendered layers 13/12"])
@pytest.mark.parametrize("ending", ["done", "answer"])
def test_incomplete_or_conflicting_count_before_any_press(label, ending):
    reply = done(label) if ending == "done" else {"do": "answer", "say": "Finished."}
    result, presses, _ = run([reply], lambda n: label)
    assert presses == 0 and result.status == "unproven" and "Finished." not in result.say


def navigate(goal, reply, reveal=False):
    partial = "Rendered layers 3/12"
    screen = FakeScreen([row(1, "button", "Adjust"), row(2, "text", "Ready" if reveal else partial)], title="Rendering")
    screen.on_press = lambda s, r: s.swap(2, label=partial)
    desktop = FakeDesktop(screen, calculator=FakeScreen(key=2, pid=22, app="Calculator", bundle="test.calculator"))
    brain = FakeBrain([CLICK, reply] if reveal else reply)
    pilot = Pilot(desktop, None, lambda: brain, lambda web: brain, reflex=None)
    return pilot.run(goal), screen.pressed, desktop.did


@pytest.mark.parametrize("move", [
    {"do": "open", "app": "Calculator"},
    {"do": "go", "url": "https://example.org/"},
    {"do": "window", "window": 2},
], ids=["open", "go", "window"])
@pytest.mark.parametrize("reveal", [False, True], ids=["visible", "revealed-by-click"])
def test_navigation_cannot_finish_a_partial_batch(move, reveal):
    claim = "All 12 layers rendered."
    result, presses, moves = navigate(GOAL, dict(move, say=claim), reveal)
    assert presses == ([1] if reveal else []) and not moves
    assert result.status == "unproven" and claim not in result.say


def test_unrelated_navigation_can_still_finish():
    reply = {"do": "open", "app": "Calculator", "say": "Calculator is open."}
    result, presses, moves = navigate("Open Calculator", reply)
    assert not presses and moves == ["open Calculator"]
    assert result.status == "done" and result.say == reply["say"]


@pytest.mark.parametrize("swap", [False, True])
def test_renderer_can_be_opened_before_the_first_batch_press(swap):
    final = "Rendered layers 12/12"
    launcher = FakeScreen([row(1, "text", "Applications")], app="Launcher", title="Apps")
    renderer = FakeScreen([row(1, "button", "Adjust"), row(2, "text", "Rendered layers 11/12")],
                          key=2, pid=22, app="Renderer", title="Rendering")
    desktop = FakeDesktop(launcher, apps=("Renderer",), renderer=renderer)

    def advance(s, button):
        s.swap(2, label=final)
        if swap:
            desktop.front = FakeScreen(list(s.rows), key=3, pid=22, app=s.app, title=s.title)

    renderer.on_press = advance
    brain = FakeBrain({"do": "open", "app": "Renderer"}, [CLICK, done(final)])
    pilot = Pilot(desktop, None, lambda: brain, lambda web: brain, reflex=None)
    pilot._settle = lambda: None
    result = pilot.run(GOAL)
    assert desktop.did == ["open Renderer"] and not launcher.did and renderer.pressed == [1]
    if swap:
        assert result.status in ("unproven", "stopped") and "Finished." not in result.say
    else:
        assert result.status == "done"


def test_named_relative_batch_starts_in_the_opened_app():
    launcher = FakeScreen([], app="Desktop", title="Desktop")
    practice = FakeScreen([row(1, "button", "Adjust"), row(2, "text", "Rendered layer 2 of 12")],
                          key=2, pid=22, app="Practice", title="Practice")
    desktop = FakeDesktop(launcher, apps=("Practice",), practice=practice)
    practice.on_press = lambda s, _: s.swap(2, label=f"Rendered layer {2 + len(s.pressed)} of 12")
    final = "Rendered layer 5 of 12"
    brain = FakeBrain({"do": "open", "app": "Practice"}, [CLICK, LOOK], [CLICK, LOOK], [CLICK, done(final)])
    pilot = Pilot(desktop, None, lambda: brain, lambda web: brain, reflex=None)
    pilot._settle = lambda: None
    result = pilot.run("Render another 3 layers in Practice")
    assert desktop.did == ["open Practice"] and not launcher.did
    assert practice.pressed == [1, 1, 1] and practice.row(2).label == final and result.status == "done"


@pytest.mark.parametrize("claim", ["say", "done", "ready", "answer"])
def test_opening_an_app_is_not_layer_proof(claim):
    launcher = FakeScreen([row(1, "text", "Applications")], app="Launcher", title="Apps")
    renderer = FakeScreen([row(1, "button", "Adjust"), row(2, "text", "Ready")],
                          key=2, pid=22, app="Renderer", title="Rendering")
    desktop = FakeDesktop(launcher, apps=("Renderer",), renderer=renderer)
    opening = {"do": "open", "app": "Renderer"}
    if claim == "say":
        opening["say"] = "Finished."
    ending = done("Ready") if claim == "ready" else {"do": "answer" if claim == "answer" else "done", "say": "Finished."}
    brain = FakeBrain(opening, ending)
    pilot = Pilot(desktop, None, lambda: brain, lambda web: brain, reflex=None)
    pilot._settle = lambda: None
    result = pilot.run(GOAL)
    assert desktop.did == ["open Renderer"] and not launcher.did and not renderer.did
    assert result.status not in ("done", "answer") and "Finished." not in result.say


def test_count_appearing_during_planning_prevents_launch():
    original = FakeScreen([row(1, "button", "Adjust"), row(2, "text", "Loading")], title="Current job")
    other = FakeScreen([row(1, "text", "Rendered layers 12/12")], key=2, pid=22, app="Renderer")
    desktop = FakeDesktop(original, apps=("Renderer",), renderer=other)

    def plan(prompt):
        assert "Loading" in prompt
        # The screen reader still has the old rows until the next refresh.
        original.on_read = lambda s: s.swap(2, label="Rendered layers 2/12")
        return {"do": "open", "app": "Renderer"}

    brain = FakeBrain(plan, done("Rendered layers 12/12"))
    pilot = Pilot(desktop, None, lambda: brain, lambda web: brain, reflex=None)
    pilot._settle = lambda: None
    result = pilot.run(GOAL)
    assert original.row(2).label == "Rendered layers 2/12"
    assert not desktop.did and not original.did and not other.did
    assert result.status in ("unproven", "stopped", "ask") and "Finished." not in result.say


@pytest.mark.parametrize("mode", ["queued", "already", "ordinary"])
def test_point_after_final_click_cannot_press_adjust_again(mode):
    final = "Rendered layers 12/12"
    current = final if mode == "already" else "Rendered layers 11/12"
    screen = FakeScreen([row(1, "button", "Adjust"), row(2, "text", current)])
    screen.on_press = lambda s, _: s.swap(2, label=final)
    point = {"do": "point", "x": 62, "y": 70, "on": "Adjust"}  # center of button 1
    actions = [CLICK, point, LOOK] if mode == "queued" else [point, LOOK]
    brain = FakeBrain({"do": "see"}, actions, done(final))
    pilot = Pilot(FakeDesktop(screen), None, lambda: brain, lambda web: brain, reflex=None)
    pilot.sight = lambda s: FakeSight([("Adjust", 62, 70)], frame=s.frame)
    pilot._settle = lambda: None
    if mode != "ordinary":
        pilot.run(GOAL)
        assert screen.pressed == ([1] if mode == "queued" else []) and not screen.touched
    else:
        screen.on_touch = lambda s, _: s.swap(2, label=final)
        result = pilot.run("Press Adjust")
        assert result.status == "done" and not screen.pressed and len(screen.touched) == 1


@pytest.mark.parametrize("goal", [GOAL, "Press Adjust and choose Next Layer from the Render menu"])
def test_menu_after_final_click_cannot_advance_the_batch(goal):
    final = "Rendered layers 12/12"
    screen = FakeScreen([row(1, "button", "Adjust"), row(2, "text", "Rendered layers 11/12")])
    path = ["Render", "Next Layer"]
    screen.menus = [path]
    screen.on_press = lambda s, _: s.swap(2, label=final)
    screen.on_menu = lambda s, _: s.swap(2, label="Next layer selected")
    brain = FakeBrain([CLICK, {"do": "menu", "path": path}, LOOK],
                      done(final if goal == GOAL else "Next layer selected"))
    pilot = Pilot(FakeDesktop(screen), None, lambda: brain, lambda web: brain, reflex=None, approve=lambda _: True)
    pilot._settle = lambda: None
    result = pilot.run(goal)
    if goal == GOAL:
        assert screen.did == ["press Adjust"]
    else:
        assert screen.did == ["press Adjust", "menu Render/Next Layer"] and result.status == "done"


@pytest.mark.parametrize("mode", ["stable", "before-press", "before-proof", "missing", "two-selected"])
def test_batch_stays_on_the_original_browser_tab(mode):
    final = "Rendered layers 12/12"
    screen = FakeScreen([
        row(1, "button", "Adjust", web=True), row(2, "text", "Rendered layers 11/12", web=True),
        row(3, "tab", "Rendering", selected=True), row(4, "tab", "Rendering", selected=mode == "two-selected"),
    ], app="Browser", browser=True, title="Rendering", url="https://render.invalid/job")
    # A second tab can reuse the URL, title, selected row number and all the page labels.
    identities = {1: ("bus", "adjust"), 2: ("bus", "count"), 3: ("bus", "first"), 4: ("bus", "second")}
    screen.row_identity = identities.get
    screen.tab_identity = lambda: None if mode == "missing" else identities[3]

    def emit(kind, **details):
        if kind == "touch" and mode == "before-press":
            identities[3], identities[4] = identities[4], identities[3]

    def progress(s, button):
        if mode == "before-proof":
            identities[3], identities[4] = identities[4], identities[3]
        s.swap(2, label=final)

    screen.on_press = progress
    brain = FakeBrain([CLICK, done(final)])
    pilot = Pilot(FakeDesktop(screen), None, lambda: brain, lambda web: brain, reflex=None, emit=emit)
    result = pilot.run(GOAL)
    assert screen.pressed == ([1] if mode in ("stable", "before-proof") else [])
    if mode == "stable":
        assert result.status == "done"
    else:
        assert result.status in ("unproven", "stopped") and "Finished." not in result.say


def test_partial_screen_selection_change_does_not_prove_completion():
    screen = FakeScreen([row(1, "button", "Adjust"), row(2, "text", "Rendered layers 3/12"),
                         row(3, "text", "Selection A")])
    screen.partial = True
    screen.on_press = lambda s, _: s.swap(3, label="Selection B")
    claim = "All 12 layers rendered."
    brain = FakeBrain([CLICK, dict(done("Selection B"), say=claim)])
    pilot = Pilot(FakeDesktop(screen), None, lambda: brain, lambda web: brain, reflex=None)
    result = pilot.run(GOAL)
    assert result.status == "unproven" and claim not in result.say


@pytest.mark.parametrize("key", ["enter", "space"])
@pytest.mark.parametrize("mode", ["already", "queued", "valid"])
def test_activation_keys_obey_the_visible_count(key, mode):
    final = "Rendered layers 12/12"
    current = final if mode == "already" else "Rendered layers 11/12"
    screen = FakeScreen([row(1, "button", "Adjust"), row(2, "text", current)])
    screen.at = 1
    screen.on_press = screen.on_key = lambda s, _: s.swap(2, label=final)
    actions = [CLICK] if mode == "queued" else []
    brain = FakeBrain([*actions, {"do": "key", "keys": key}, LOOK], done(final))
    # Plain Return normally asks first. Approve only inside this fake desktop
    # so a declined prompt cannot hide a stale dispatch.
    pilot = Pilot(FakeDesktop(screen), None, lambda: brain, lambda web: brain, reflex=None, approve=lambda _: True)
    pilot._settle = lambda: None
    pilot.run(GOAL)
    assert screen.did == {"already": [], "queued": ["press Adjust"], "valid": [f"key {key}"]}[mode]


def test_enter_must_still_be_approved_and_rechecked():
    for reply in ("decline", "changed", "stop"):
        screen = FakeScreen([row(1, "button", "Adjust"), row(2, "text", "Rendered layers 11/12")])
        screen.at = 1
        brain = FakeBrain([{"do": "key", "keys": "enter"}, LOOK])
        asked = []

        def approve(question):
            asked.append(question)
            if reply == "changed":
                screen.swap(2, label="Rendered layers 12/12")
            elif reply == "stop":
                pilot.halt()
            return reply != "decline"

        pilot = Pilot(FakeDesktop(screen), None, lambda: brain, lambda web: brain, reflex=None, approve=approve)
        result = pilot.run(GOAL)
        assert asked and not screen.did and result.status in ("declined", "stopped", "unproven", "ask")


@pytest.mark.parametrize("aggregate", [False, True])
def test_item_number_is_not_a_completed_count(aggregate):
    item, total = "Rendered layer #12", "Rendered 12 of 12 layers"
    screen = FakeScreen([row(1, "button", "Adjust"), row(2, "text", "Ready")], title="Rendering")
    screen.on_press = lambda s, _: s.swap(2, label=item)

    def redraw(prompt):
        assert item in prompt
        screen.swap(2, label=total)
        return LOOK

    ending = [redraw, done(total)] if aggregate else [done(item)]
    brain = FakeBrain([CLICK, LOOK], *ending)
    pilot = Pilot(FakeDesktop(screen), None, lambda: brain, lambda web: brain, reflex=None)
    pilot._settle = lambda: None
    result = pilot.run(GOAL)
    assert screen.pressed == [1] and item in brain.asked[1]
    if aggregate:
        assert result.status == "done" and total in brain.asked[2]
    else:
        assert result.status == "unproven" and "Finished." not in result.say


@pytest.mark.parametrize("updates", [True, False])
def test_final_count_can_settle_after_the_press(updates):
    final = "Rendered layers 12/12"
    screen = FakeScreen([row(1, "button", "Adjust"), row(2, "text", "Rendered layers 11/12")])
    after = []

    def read(s):
        if s.pressed:
            after.append(s.row(2).label)
            if updates and len(after) == 2:
                s.swap(2, label=final)

    screen.on_read = read
    brain = FakeBrain([CLICK, done(final)])
    pilot = Pilot(FakeDesktop(screen), None, lambda: brain, lambda web: brain, reflex=None)
    pilot.PROOF = (.1, .1)
    result = pilot.run(GOAL)
    assert screen.pressed == [1] and len(brain.asked) == 1
    assert after and after[0] == "Rendered layers 11/12"
    if updates:
        assert len(after) >= 2 and result.status == "done"
    else:
        assert result.status == "unproven" and "Finished." not in result.say


@pytest.mark.parametrize("allow", [False, True])
def test_first_approval_does_not_consume_later_batch_credit(allow):
    screen = FakeScreen([row(1, "button", "Adjust"), row(2, "text", "Rendered layers 0/12")])
    screen.at = 1
    screen.on_key = screen.on_press = lambda s, _: s.swap(2, label=f"Rendered layers {len(s.did)}/12")
    approvals = []

    def approve(question):
        approvals.append((question, len(screen.did)))
        return allow

    brain = FakeBrain([{"do": "key", "keys": "enter"}, LOOK], *([[CLICK, LOOK]] * 11),
                      done("Rendered layers 12/12"))
    pilot = Pilot(FakeDesktop(screen), None, lambda: brain, lambda web: brain, reflex=None, approve=approve)
    pilot._settle = lambda: None
    result = pilot.run(GOAL)
    assert pilot.approval_count == len(approvals) == 1 and approvals[0][0] and approvals[0][1] == 0
    if not allow:
        assert result.status == "declined" and not screen.did
        return
    assert screen.did == ["key enter"] + ["press Adjust"] * 11 and result.status == "done"


def test_a_scanning_request_checks_scanned_pages():
    label = "Scanned pages 3/12"
    result, presses, _ = run([done(label)], lambda n: label, "Finish scanning all 12 pages")
    assert result.status == "unproven" and presses == 0


def test_click_and_changed_in_one_reply_need_the_final_count():
    labels = ["Rendered layers 0/12", "Rendered layers 1/12", "Rendered layers 12/12"]
    result, presses, calls = run([[CLICK, done()], [CLICK, done(labels[-1])]], labels.__getitem__)
    assert result.status == "done" and presses == calls == 2


@pytest.mark.parametrize("goal", [
    "Render another 3 layers",
    "Render another 3 layers in Rendering",
    'Render 3 more layers in "Rendering"',
])
def test_another_three_layers_counts_from_the_initial_two(goal):
    plan = [[CLICK, done("Rendered layer 3")], [CLICK, LOOK], [CLICK, done("Rendered layer 5")]]
    result, presses, calls = run(plan, lambda n: f"Rendered layer {2+n}", goal)
    assert result.status == "done" and presses == calls == 3


@pytest.mark.parametrize("change", ["none", "wrong title", "renamed", "other window", "duplicate", "reused"])
def test_named_batch_needs_the_same_window_and_one_original_counter(change):
    title = "Rendering Preview" if change == "wrong title" else "Rendering"
    screen = FakeScreen([row(1, "button", "Adjust"), row(2, "text", "Rendered layer 2")], title=title)
    desktop = FakeDesktop(screen)
    identities = {1: ("bus", "adjust"), 2: ("bus", "counter"), 3: ("bus", "chat")}
    screen.row_identity = identities.get
    final = "Rendered layer 5"

    def progress(s, button):
        s.swap(2, label=f"Rendered layer {2 + len(s.pressed)}")
        if len(s.pressed) != 3:
            return
        if change == "renamed":
            s.title = "Rendering Preview"
        elif change == "other window":
            desktop.front = FakeScreen(list(s.rows), key=2, title=title)
        elif change == "duplicate":
            s.rows.append(row(3, "text", final, hint="Chat"))
        elif change == "reused":
            identities[2] = identities[3]

    screen.on_press = progress
    brain = FakeBrain([CLICK, LOOK], [CLICK, LOOK], [CLICK, done(final)])
    pilot = Pilot(desktop, None, lambda: brain, lambda web: brain, reflex=None)
    pilot._settle = lambda: None
    result = pilot.run('Render 3 more layers in "Rendering"')
    assert screen.pressed == ([] if change == "wrong title" else [1, 1, 1])
    if change == "none":
        assert result.status == "done"
    else:
        assert result.status in ("unproven", "stopped", "ask") and "Finished." not in result.say


@pytest.mark.parametrize("goal", ["Render another 3 layers", "Render the next 3 layers", "Render 3 more layers"])
def test_a_relative_target_can_be_part_of_a_larger_job(goal):
    plan = [[CLICK, LOOK], [CLICK, LOOK], [CLICK, done("Rendered layer 5 of 12")]]
    result, presses, _ = run(plan, lambda n: f"Rendered layer {2+n} of 12", goal)
    assert result.status == "done" and presses == 3


@pytest.mark.parametrize("first", ["Ready", "Rendered layer 2 of 4", "Rendered layer 2 of 12"])
def test_a_relative_target_needs_the_same_viable_job(first):
    plan = [[CLICK, done("Rendered layer 3 of 20")], [CLICK, LOOK]]
    result, presses, _ = run(plan, lambda n: "Rendered layer 3 of 20" if n else first, "Render another 3 layers")
    assert result.status == "unproven" and presses == int(first.endswith("12"))


def test_an_answer_cannot_count_existing_layers_as_new():
    claim = {"do": "answer", "say": "Finished."}
    result, presses, _ = run([claim], lambda n: "Rendered layer 3", "Render another 3 layers")
    assert not presses and result.status == "unproven" and claim["say"] not in result.say


def test_a_saved_preview_cannot_replace_a_missing_layer_count():
    labels = ["Rendered layer 2", "Saving preview", "Preview saved"]
    plan = [[CLICK, LOOK], [CLICK, LOOK], done("Preview saved")]
    result, presses, _ = run(plan, labels.__getitem__, "Render 12 layers")
    assert presses == 1 and result.status == "unproven" and "Finished." not in result.say


@pytest.mark.parametrize("claim", [done("Preview saved"), {"do": "answer", "say": "Finished."}])
def test_a_missing_count_blocks_a_claim_even_without_a_second_press(claim):
    labels = ["Rendered layer 2", "Preview saved"]
    result, presses, _ = run([[CLICK, LOOK], claim], labels.__getitem__, "Render 12 layers")
    assert presses == 1 and result.status == "unproven" and claim["say"] not in result.say


def test_missing_layer_count_can_return_without_another_press():
    screen = FakeScreen([row(1, "button", "Adjust"), row(2, "text", "Rendered layer 2")], title="Rendering")
    screen.on_press = lambda s, _: s.swap(2, label="Saving preview")

    def redraw(prompt):
        assert "Saving preview" in prompt
        screen.swap(2, label="Rendered layer 12")
        return LOOK

    brain = FakeBrain([CLICK, LOOK], redraw, done("Rendered layer 12"))
    pilot = Pilot(FakeDesktop(screen), None, lambda: brain, lambda web: brain, reflex=None)
    pilot._settle = lambda: None
    result = pilot.run("Render 12 layers")
    assert result.status == "done" and screen.pressed == [1] and len(brain.asked) == 3


@pytest.mark.parametrize("extra", [3, 4])
def test_a_completed_relative_batch_cannot_restart_after_a_redraw(extra):
    final = "Rendered layer 5 of 12"
    screen = FakeScreen([row(1, "button", "Adjust"), row(2, "text", "Rendered layer 2 of 12"),
                         row(3, "button", "Next layer")], title="Rendering")
    screen.row_identity = {1: ("bus", "adjust"), 2: ("bus", "counter"), 3: ("bus", "next")}.get

    def advance(s, button):
        current = int(s.row(2).label.split()[2])
        s.swap(2, label=f"Rendered layer {current + 1} of 12")

    def preview(prompt):
        screen.swap(2, label="Saving preview")
        return LOOK

    def rollback(prompt):
        screen.swap(2, label="Rendered layer 4 of 12")
        return LOOK

    screen.on_press = advance
    # A different control avoids the ordinary duplicate-press guard when the
    # redraw restores exactly what Adjust saw before the third press.
    advance_again = {"do": "click", "id": 3}
    brain = FakeBrain([CLICK, LOOK], [CLICK, LOOK], [CLICK, advance_again, LOOK], preview, rollback,
                      [advance_again, LOOK], [advance_again, done("Rendered layer 6 of 12")])
    pilot = Pilot(FakeDesktop(screen), None, lambda: brain, lambda web: brain, reflex=None)
    pilot._settle = lambda: None
    result = pilot.run(f"Render another {extra} layers")
    assert final in brain.asked[3] and "Saving preview" in brain.asked[4]
    assert "Rendered layer 4 of 12" in brain.asked[5]
    if extra == 3:
        assert screen.pressed == [1, 1, 1]
    else:
        assert screen.pressed == [1, 1, 1, 3, 3] and result.status == "done"


def test_redraw_before_the_goal_still_allows_progress():
    counts = [96, 97, 95, 96, 97, 98]
    plan = [[CLICK, LOOK]] * 4 + [[CLICK, done("Rendered layer 98 of 98")]]
    result, presses, _ = run(plan, lambda n: f"Rendered layer {counts[n]} of 98", "Render all 98 layers")
    assert result.status == "done" and presses == 5


def test_a_jump_is_not_permission_for_another_press():
    labels = ["Rendered layers 0/12", "Rendered layers 3/12", "Rendered layers 12/12"]
    result, presses, calls = run([[CLICK, done()], [CLICK, done(labels[-1])]], labels.__getitem__)
    assert result.status == "unproven" and presses == calls == 1


def test_recovering_a_previous_jump_does_not_earn_a_retry():
    counts = [0, 8, 7, 8, 12]
    plan = [[CLICK, LOOK], [CLICK, LOOK], [CLICK, done()], [CLICK, done("Rendered layers 12/12")]]
    result, presses, calls = run(plan, lambda n: f"Rendered layers {counts[n]}/12")
    assert result.status == "unproven" and presses == calls == 3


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


def test_first_press_reveals_the_total_before_the_second_press():
    final = "Rendered layers 12/12"
    result, presses, _ = run([[CLICK, CLICK, LOOK], done(final)], lambda n: final if n else "Ready")
    assert result.status == "done" and presses == 1


@pytest.mark.parametrize("late", ["Rendered layers 3/12", "Rendered layers 13/12", "Ready"])
def test_the_final_evidence_read_can_withdraw_an_apparent_completion(monkeypatch, late):
    original = Pilot._missing

    def changed_at_read(self, expect, before):
        self.screen.swap(2, label=late)
        return original(self, expect, before)

    monkeypatch.setattr(Pilot, "_missing", changed_at_read)
    label = lambda n: f"Rendered layers {11+n}/12"
    result, presses, _ = run([[CLICK, done()]], label)
    assert presses == 1 and result.status == "unproven" and "Finished." not in result.say


@pytest.mark.parametrize("change", ["count", "url", "front", "disabled", "renamed", "duplicate", "partial", "destination", "none"])
def test_recheck_the_count_and_target_after_highlighting(change):
    touched = []

    def highlight(screen, desktop):
        touched.append(change)
        if change == "count":
            screen.swap(2, label="Rendered layers 12/12")
        elif change == "url":
            screen.url = "fake://other"
        elif change == "front":
            desktop.front = FakeScreen(key=2, title="Other")
        elif change == "disabled":
            screen.swap(1, enabled=False)
        elif change == "renamed":
            screen.swap(1, label="Publish")
        elif change == "partial":
            screen.partial = True
        elif change == "duplicate":
            screen.rows.append(row(1, "button", "Adjust"))
        elif change == "destination":
            screen.swap(1, url="fake://other")

    label = lambda n: f"Rendered layers {11+n}/12"
    result, presses, _ = run([[CLICK, LOOK], done(label(1))], label, on_touch=highlight)
    assert touched
    if change == "none":
        assert presses == 1 and result.status == "done"
    else:
        assert presses == 0 and result.status in ("unproven", "stopped")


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
    ('Search for "Render another 3 layers in Rendering"', "layers"),
    ('Type "Render 3 more layers in Rendering"', "layers"),
])
def test_unrelated_counters_do_not_override_ordinary_checks(goal, unit):
    label = lambda n: f"Rendered {unit} {n}/12"
    result, presses, _ = run([[CLICK, done(label(1))]], label, goal)
    assert result.status == "done" and presses == 1
