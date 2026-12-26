"""Only a local, live chess question can turn a color into permission to play."""
import pytest
from fake import FakeBrain, FakeDesktop, FakeScreen, row

from terp.pilot import Pilot

GOAL = "Win or draw this chess game. Tell me who won when I return."
CLICK = dict(do="click", id=1)


def game(turn="White to move", action=CLICK):
    s = FakeScreen([row(1, "button", "Square e4"), row(2, "text", turn),
                    row(3, "text", "1. e4 e5 2. Nf3 Nc6"), row(4, "text", "00:58"),
                    row(5, "tab", "Chess", selected=True), row(6, "text", "Unrelated chat")],
                   app="Chess", title="Board", browser=True, url="https://chess.invalid/game")
    brain = FakeBrain(action)
    p = Pilot(FakeDesktop(s), None, lambda: brain, lambda web: brain)
    p._settle = lambda: None
    waits = []
    def rest(seconds):
        waits.append(seconds)
        assert len(waits) < 6
    p._rest = rest
    asked = p.run(GOAL)
    assert asked.status == "ask" and "White or Black" in asked.say
    assert not asked.used_model and not brain.freshened and not s.did and not p.screen
    assert "Unrelated chat" not in repr(p._side_question)
    return p, s, brain


@pytest.mark.parametrize("side,score,status", [
    ("White", "1-0", "done"), ("Black", "0-1", "done"), ("White", "0-1", "unproven"),
    ("White", "1/2-1/2", "done"),
])
def test_side_is_separate_from_the_original_goal(side, score, status):
    p, s, b = game(side + " to move")
    s.on_press = lambda s, _: s.swap(2, label=score)
    s.swap(4, label="00:55")
    assert p.run(side, quick=True) is None
    result = p.run(side + ".", talk=["user: play as the opposite color"])
    assert result.status == status and score in result.on_return and not result.aloud
    assert GOAL in b.asked[0] and "play as " + side in b.asked[0] and "opposite color" not in b.asked[0]
    assert p.run(side).status == "ask" and len(b.asked) == 1 and s.pressed == [1]


def test_color_does_not_grant_a_move_on_their_turn():
    p, s, b = game("Black to move")
    p._rest = lambda _: p.halt()
    assert p.run("White").status == "stopped" and not b.asked and not s.did


@pytest.mark.parametrize("reply", ["Yes", "No", "Either", "White or Black?", "White?", "Play it"])
def test_an_unclear_answer_is_never_a_planner_goal(reply):
    p, s, b = game()
    assert p.run(reply).status == "ask"
    assert p.run("White").status == "ask" and not s.did and not b.freshened


@pytest.mark.parametrize("change", [
    "stop", "expired", "guest", "another request", "partial", "dialog",
    "app", "pid", "key", "url", "tab", "history", "square", "turn", "private",
])
def test_a_lost_or_stale_question_cannot_be_recovered_from_talk(change):
    p, s, b = game()
    if change == "stop":
        p.halt()
    elif change == "expired":
        asked, until, stamp = p._side_question
        p._side_question = asked, until - 31, stamp
    elif change == "guest":
        assert p.run("White", guest=True).status == "ask"
    elif change == "another request":
        assert p.run("Stop waiting").status in ("done", "ask", "fail")
    elif change == "partial":
        s.partial = True
    elif change == "dialog":
        s.dialog = 1
    elif change == "tab":
        s.swap(5, selected=False)
    elif change == "history":
        s.swap(3, label="1. d4 d5 2. Nf3 Nc6")
    elif change == "square":
        s.swap(1, label="Square d4")
    elif change == "turn":
        s.swap(2, label="Black to move")
    elif change == "private":
        p.services = type("Private", (), {"private": lambda self, thing: True})()
    else:
        setattr(s, change, 999 if change in ("pid", "key") else "other")
    result = p.run("White", talk=["user: " + GOAL, "terp: Which side should I play, White or Black?"])
    assert result.status in ("unproven", "ask") and not p.wrong
    assert not s.did and not b.freshened and not p.answering_chess_side("White")


def test_position_must_still_match_when_the_planner_returns():
    def change(_):
        s.swap(3, label="1. d4 d5 2. Nf3 Nc6")
        return CLICK
    p, s, b = game(action=change)
    assert p.run("White").status == "stopped"
    assert len(b.asked) == 1 and not s.did
