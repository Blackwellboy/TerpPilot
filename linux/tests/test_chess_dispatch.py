"""A second reader numbers its own rows. Only the same board may receive the input."""
import pytest

from fake import FakeBrain, FakeDesktop, FakeScreen, Rect, row
from terp.pilot import Pilot


def pilot(screen, *actions):
    brain = FakeBrain(*actions)
    p = Pilot(FakeDesktop(screen), None, lambda: brain, lambda web: brain)
    p._settle = lambda: None
    waits = []

    def rest(seconds):
        waits.append(seconds)
        assert len(waits) < 6
        p._check()

    p._rest = rest
    return p, brain


def reader(first):
    s = FakeScreen([
        row(first, "button", "Square e4", "White pawn", frame=Rect(320, 320, 40, 40)),
        row(first + 1, "text", "White to move", frame=Rect(80, 50, 120, 25)),
        row(first + 2, "text", "Move 3", frame=Rect(80, 80, 120, 25)),
        row(first + 3, "text", "1. e4 e5 2. Nf3 Nc6", frame=Rect(80, 110, 120, 25)),
    ], app="Browser", browser=True, url="https://chess.invalid/game")
    s.identities = {first + i: ("bus", name) for i, name in enumerate(("square", "turn", "counter", "moves"))}
    s.row_identity = s.identities.get
    s.tab_identity = lambda: ("bus", "tab")
    return s


@pytest.mark.parametrize("change", [
    None, "square", "turn", "counter", "moves", "missing", "number", "piece", "notation", "tab", "cached",
])
def test_side_reply_checks_the_accessibles_at_dispatch(change):
    cached, fresh = reader(90), reader(42)
    cached.twin = lambda: fresh
    if change in ("square", "turn", "counter", "moves"):
        fresh.identities[("square", "turn", "counter", "moves").index(change) + 42] = ("bus", "other")
    elif change == "missing":
        del fresh.identities[42]
    elif change == "number":
        fresh.swap(44, label="Move 4")
    elif change == "piece":
        fresh.swap(42, value="Black pawn")
    elif change == "notation":
        fresh.swap(45, label="1. d4 d5 2. Nf3 Nc6")
    elif change == "tab":
        fresh.tab_identity = lambda: ("bus", "other tab")

    def win(s, button):
        s.swap(91, label="White won")
        fresh.swap(43, label="White won")

    cached.on_press = win
    def choose(_):
        if change == "cached":
            cached.identities[90] = ("bus", "replacement")
        return dict(do="click", id=90)

    p, b = pilot(cached, choose)
    assert p.run("Play chess").status == "ask" and not b.asked
    result = p.run("White")
    assert len(b.asked) == 1 and not fresh.did and not p.wrong
    if change:
        assert result.status == "stopped" and not cached.did
    else:
        assert result.status == "done" and "White won" in result.say and cached.pressed == [90]


@pytest.mark.parametrize("change", [
    None, "clock", "label", "identity", "fresh label", "fresh identity", "disabled", "checkmate", "stop",
])
def test_normal_turn_rechecks_square_after_highlight(change):
    cached, fresh = reader(90), reader(42)
    cached.twin = lambda: fresh
    # No side question. Row numbers differ even when the accessible is the same.
    for screen, first in ((cached, 90), (fresh, 42)):
        screen.swap(first + 1, label="Your turn")
        if change == "clock":
            screen.rows.append(row(first + 4, "text", "04:59", frame=Rect(80, 140, 80, 25)))
            screen.identities[first + 4] = ("bus", "clock")

    def win():
        cached.swap(91, label="White won by checkmate")
        fresh.swap(43, label="White won by checkmate")

    cached.on_press = lambda *_: win()
    p, brain = pilot(cached, dict(do="click", id=90))
    highlights = []

    def interrupt(what, **more):
        if what != "touch":
            return
        highlights.append(more["frame"])
        if change in ("label", "fresh label"):
            fresh.swap(42, label="Square e5")
            if change == "label":
                cached.swap(90, label="Square e5")
        elif change in ("identity", "fresh identity"):
            fresh.identities[42] = ("bus", "replacement")
            if change == "identity":
                cached.identities[90] = ("bus", "replacement")
        elif change == "disabled":
            fresh.swap(42, enabled=False)
        elif change == "clock":
            fresh.swap(46, label="04:58")
        elif change == "checkmate":
            win()
        elif change == "stop":
            p.halt()

    p.emit = interrupt
    result = p.run("Play chess")
    assert highlights == [cached.row(90).frame] and len(brain.asked) == 1 and not fresh.did
    if change in (None, "clock"):
        assert cached.pressed == [90] and result.status == "done" and "White won" in result.say
    else:
        assert not cached.did
        if change == "stop":
            assert result.status == "stopped"
        elif change != "checkmate":
            assert result.status in ("stopped", "unproven")


@pytest.mark.parametrize("change", [
    "counter", "notation", "both", "piece rank", "fresh rank", "dialog", "partial",
    "clock", "history panel", "rematch button", "unchanged piece",
])
def test_move_requires_the_position_seen_by_the_planner(change):
    cached, fresh = reader(90), reader(42)
    cached.twin = lambda: fresh
    for s, i in ((cached, 90), (fresh, 42)):
        s.swap(i + 1, label="Your turn")
        # Some boards include the piece after the coordinate in one label.
        s.swap(i, label="e4, White pawn", value="")

    def redraw(event, **_):
        if event != "touch":
            return
        if change in ("counter", "both"):
            fresh.swap(44, label="Move 4")
        if change in ("notation", "both"):
            fresh.swap(45, label="1. e4 e5 2. Nf3 Nc6 3. Bb5 a6")
        if change in ("piece rank", "fresh rank"):
            fresh.swap(42, label="e5, White pawn")
            if change == "piece rank":
                cached.swap(90, label="e5, White pawn")
        if change == "dialog":
            fresh.dialog = ["Resign?"]
        if change == "partial":
            fresh.partial = True
        if change == "history panel":
            for n, label in enumerate(("Previous game", "Move 23", "23. Rxd8+ Kxd8", "1-0")):
                fresh.rows.append(row(55 + n, "text", label, frame=Rect(950, 50 + n * 30, 120, 25)))
        if change == "clock":
            fresh.rows.append(row(55, "text", "04:58"))
        if change == "rematch button":
            fresh.rows.append(row(55, "button", "Rematch"))

    def win(*_):
        cached.swap(91, label="White won by checkmate")
        fresh.swap(43, label="White won by checkmate")

    cached.on_press = win
    p, b = pilot(cached, dict(do="click", id=90))
    p.emit = redraw
    result = p.run("Play chess")
    assert len(b.asked) == 1 and not fresh.did
    if change in ("clock", "history panel", "rematch button", "unchanged piece"):
        assert cached.pressed == [90] and result.status == "done"
    else:
        assert not cached.did and result.status in ("stopped", "unproven")


@pytest.mark.parametrize("changed", [False, True, "counter"])
def test_one_frameless_native_turn_uses_accessible_identity(changed):
    cached, fresh = reader(90), reader(42)
    for s, turn in ((cached, 91), (fresh, 43)):
        s.app, s.is_browser, s.url = "Chess", False, ""
        s.rows = s.rows[:2]
        s.swap(turn, label="Move 3: White to move", frame=None)
    if changed == "counter":
        fresh.swap(43, label="Move 4: White to move")
    elif changed:
        fresh.identities[43] = ("bus", "another turn")
    cached.twin = lambda: fresh

    def win(s, _):
        s.swap(91, label="White won")
        fresh.swap(43, label="White won")

    cached.on_press = win
    p, b = pilot(cached, dict(do="click", id=90))
    assert p.run("Play chess").status == "ask"
    result = p.run("White")
    assert len(b.asked) == 1 and not fresh.did
    if changed:
        assert result.status == "stopped" and not cached.did
    else:
        assert result.status == "done" and cached.pressed == [90]


@pytest.mark.parametrize("change", [None, "before start", "already playing", "moves", "empty", "dialog", "tab", "site"])
def test_already_on_chess_setup(change):
    tab = row(5, "tab", "Chess", selected=True)
    replacement = row(10, "tab", "Chess", selected=True)
    s = FakeScreen([tab, row(6, "popup", "Difficulty", "Medium"), row(7, "radio", "Hard"),
                    row(8, "button", "Start game")], browser=True, url="https://chess.invalid/setup")

    def move(s, r):
        if r.id == 7:
            s.swap(7, selected=True)
            if change == "before start":
                s.rows[0] = replacement
            if change == "already playing":
                s.twin = lambda: FakeScreen([tab, row(2, "text", "Your turn")], browser=True, url=s.url)
            if change == "moves":
                s.twin = lambda: FakeScreen([tab, row(11, "text", "1."), row(12, "button", "e4"),
                                             row(13, "button", "e5")], browser=True, url=s.url)
            if change == "empty":
                s.twin = lambda: FakeScreen([tab], browser=True, url=s.url)
            if change == "dialog":
                fresh = FakeScreen(s.rows, browser=True, url=s.url)
                fresh.dialog = 7
                s.twin = lambda: fresh
        elif r.id == 8:
            s.url = "https://other.invalid/game" if change == "site" else "https://chess.invalid/game"
            s.rows = [replacement if change == "tab" else tab,
                      row(2, "text", "Your turn"), row(3, "button", "Square e4")]
        elif r.id == 3:
            s.swap(2, label="White won")

    s.on_press = move
    p, b = pilot(s, *(dict(do="click", id=i) for i in (7, 8, 3)))
    result = p.run("Play a new game of chess on Hard")
    if change:
        assert result.status == "stopped"
        assert s.pressed == ([7, 8] if change in ("tab", "site") else [7])
    else:
        assert result.status == "done" and "White won" in result.say and s.pressed == [7, 8, 3]
        assert len(b.asked) == 3


@pytest.mark.parametrize("context", ["talk", "planner", "both"])
def test_color_can_answer_a_non_chess_question(context):
    s = FakeScreen(app="Slides")
    answer = "White" if context != "talk" else "Black, please."
    goal = "Help me choose a slide background"
    question = "Which background color?"
    ask = [dict(do="ask", say=question)] if context != "talk" else []
    p, b = pilot(s, *ask, dict(do="answer", say="White or black."))
    if ask:
        assert p.run(goal).status == "ask"
    talk = ["user: " + goal, "terp: " + question] if context != "planner" else []
    reply = p.run(answer, talk=talk)
    assert reply.status == "answer" and len(b.asked) == len(ask) + 1 and answer in b.asked[-1] and not s.did


def test_a_later_unrelated_action_does_not_rearm_a_color():
    s = reader(90)
    p, b = pilot(s, dict(do="answer", say="Nothing else."), dict(do="click", id=90))
    assert p.run("Play chess").status == "ask"
    assert p.run("What else is open?").status == "answer"
    assert p.run("White").status == "ask" and len(b.asked) == 1 and not s.did


def test_conversation_cannot_recreate_an_expired_chess_question():
    s = reader(90)
    p, b = pilot(s, dict(do="click", id=90))
    talk = ["user: Play chess", "terp: Which side should I play, White or Black?"]
    assert p.run("White", talk=talk).status == "ask"
    assert p.run("White").status == "ask"
    assert not b.asked and not s.did


@pytest.mark.parametrize("use_history", [False, True])
@pytest.mark.parametrize("specific", [False, True])
def test_only_a_new_color_question_supersedes_chess(use_history, specific):
    s = reader(90)
    ask = "Which background color?" if specific else "What should I do next?"
    first = "Change the slide background" if specific else "What else is open?"
    actions = [] if use_history else [dict(do="ask", say=ask)]
    p, b = pilot(s, *actions, dict(do="answer", say="Color chosen."))
    if not use_history:
        assert p.run("Play chess").status == "ask"
        assert p.run(first).status == "ask"
    talk = ["user: Play chess", "terp: Which side should I play, White or Black?",
            "user: " + first, "terp: " + ask]
    result = p.run("White", talk=talk)
    assert result.status == ("answer" if specific else "ask")
    assert len(b.asked) == len(actions) + int(specific) and not s.did


@pytest.mark.parametrize("change", ["fresh", "both", None])
def test_direct_side_pins_the_framed_turn_before_planning(change):
    cached, fresh = reader(90), reader(42)
    cached.twin = lambda: fresh

    def choose(_):
        if change:
            fresh.identities[43] = ("bus", "other turn")
        if change == "both":
            cached.identities[91] = fresh.identities[43]
        return dict(do="click", id=90)

    def win(s, _):
        s.swap(91, label="White won")
        fresh.swap(43, label="White won")

    cached.on_press = win
    p, b = pilot(cached, choose)
    result = p.run("Play chess as White")
    assert len(b.asked) == 1 and not fresh.did
    if change:
        assert not cached.did and result.status in ("stopped", "unproven")
    else:
        assert cached.pressed == [90] and result.status == "done"


def test_side_reply_preserves_only_the_requested_post_game_app():
    s = reader(90)
    s.on_press = lambda s, r: s.swap(91, label="White won")
    p, brain = pilot(s, {"do": "click", "id": 90})
    notes = FakeScreen(app="Notes", pid=192, key=9, bundle="notes")
    p.desktop.apps.add("Notes")
    p.desktop.others["notes"] = notes
    goal = "Play chess and tell me who won. Then open Notes."
    assert p.run(goal, quick=True) is None
    assert p.run(goal).status == "ask" and not p.desktop.did and not brain.asked
    out = p.run("White")
    assert out.status == "done" and "White won" in out.say and "Notes" in out.say
    assert len(brain.asked) == 1 and "Then open Notes" not in brain.asked[0]
    assert s.pressed == [90] and p.desktop.did == ["open Notes"]
    assert p.run("White").status == "ask" and p.desktop.did == ["open Notes"]


@pytest.mark.parametrize("ending", ["Black won", "Black to move", "", "White won", "conflict", "partial"])
def test_last_independent_read_must_confirm_the_report(ending):
    cached, fresh = reader(90), reader(42)
    cached.twin = lambda: fresh

    def finish(s, _):
        s.swap(91, label="White won")
        s.rows.append(row(95, "text", "1-0", frame=Rect(80, 75, 120, 25)))
        fresh.swap(43, label="White won" if ending in ("conflict", "partial") else ending)
        if ending == "conflict":
            fresh.rows.append(row(47, "text", "0-1", frame=Rect(80, 75, 120, 25)))
        fresh.partial = ending == "partial"

    cached.on_press = finish
    p, b = pilot(cached, dict(do="click", id=90))
    assert p.run("Play chess. Tell me who won when I get back.").status == "ask"
    result = p.run("White")
    assert cached.pressed == [90] and len(b.asked) == 1 and not fresh.did and not p.wrong
    if ending == "White won":
        assert result.status == "done" and "White won" in result.on_return
    else:
        assert result.status == "unproven" and not result.on_return and "White won" not in result.say


@pytest.mark.parametrize("change", [
    "renumbered", "deferred", "notation", "replaced", "reused number", "missing", "different line", "duplicate",
])
def test_mating_move_must_survive_the_independent_reader(change):
    cached, fresh = reader(90), reader(42)
    cached.twin = lambda: fresh
    for s, first in ((cached, 90), (fresh, 42)):
        s.swap(first, label="Square f7", value="Black pawn")
        s.swap(first + 2, label="Move 4")
        s.swap(first + 3, label="1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6")

    def finish(s, _):
        s.swap(91, label="White won")
        fresh.swap(43, label="White won")
        s.swap(93, label="4. Qxf7#")
        fresh.swap(45, label="4.Qxf7#")
        if change == "notation":
            fresh.swap(45, label="4. Bxf7#")
        elif change == "replaced":
            fresh.identities[45] = ("bus", "other moves")
        elif change == "reused number":
            fresh.rows[-1] = s.row(93)
            fresh.identities[93] = ("bus", "other moves")
        elif change == "missing":
            del fresh.identities[45]
        elif change == "different line":
            fresh.swap(45, frame=Rect(80, 90, 120, 25))
        elif change == "duplicate":
            fresh.rows.append(row(46, "text", "4. Qxf7#", frame=fresh.row(45).frame))
            fresh.identities[46] = ("bus", "duplicate")

    cached.on_press = finish
    p, b = pilot(cached, dict(do="click", id=90))
    goal = "Play chess as White until checkmate. Explain your best move"
    result = p.run(goal + (" when I return." if change == "deferred" else "."))
    assert cached.pressed == [90] and len(b.asked) == 1 and not fresh.did and not p.wrong
    if change in ("renumbered", "deferred"):
        assert result.status == "done"
        assert "4.Qxf7#" in (result.on_return if change == "deferred" else result.say)
        if change == "deferred":
            assert "Qxf7" not in result.say
    else:
        assert result.status == "unproven" and not result.on_return and "xf7" not in result.say
