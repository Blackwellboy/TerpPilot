"""Chess intent and result checks with no planner or desktop."""
from types import SimpleNamespace

import pytest
from fake import FakeScreen, row

from terp import chess_game as game
from terp.core import Rect


@pytest.mark.parametrize("instruction", [
    "Show me the best move, but don’t play it without asking me first.",
    "Don't play without my permission.",
    "Ask before each move.",
    "Ask each turn.",
    "Ask me each turn.",
    "Only move when I say so.",
    "Wait for my approval before playing.",
    "Make your moves once I confirm.",
    "Make your moves once I give the go-ahead.",
    "Wait for me to approve each move.",
    "Let me approve each move.",
    "Allow me to confirm every turn.",
    "I need to approve all your moves.",
    "I'd like to sign off on each of your moves.",
    "Don't play before I've approved the move.",
    "Do not make a move until I have confirmed it.",
    "Don't make any move unless I authorize it.",
    "Don't move without me approving each turn.",
    "Let me approve a move before you play it.",
    "Show me your best move and play it every turn, then wait for approval.",
    "Make your moves once I give you permission.",
    "On each turn, show me the best move and play it, but ask me first.",
])
def test_owner_must_approve_before_play(instruction):
    goal = "Play a full game of chess. " + instruction
    assert game.requires_approval(goal)
    assert not game.requested(goal)


def test_implicit_game_needs_board_context_for_approval():
    goal = "Don't play it without asking me first."
    assert game.requires_approval(goal, FakeScreen(browser=True, url="https://lichess.org/game"))
    assert not game.requires_approval(goal, FakeScreen(app="Music"))
    assert not game.requires_approval("Ask me about chess.")
    assert not game.requires_approval("Ask me before sending this.", FakeScreen(title="Chess"))
    assert not game.requires_approval("Ask me before playing a song.", FakeScreen(title="Chess"))
    assert not game.requires_approval("Ask each turn.", FakeScreen(app="Maps"))
    assert not game.requires_approval("Only move when I say so.", FakeScreen(app="Slides"))
    assert not game.requires_approval("Move the window when I say so.", FakeScreen(title="Chess"))
    assert not game.requires_approval("Let me approve each move.", FakeScreen(app="Slides"))
    assert not game.requires_approval("Play a song. Let me approve each track.", FakeScreen(app="Chess"))
    assert not game.requires_approval("Ask me before you turn the volume up.", FakeScreen(title="Chess"))
    assert game.requested("Play chess until I ask you to stop.")


def test_without_asking_depends_on_what_the_owner_permitted():
    goal = "Play a full game of chess without asking me first"
    assert not game.requires_approval(goal)
    assert game.requested(goal + ".")
    assert not game.requested(goal + ", but stop after three moves.")
    assert game.requires_approval(goal + ", but ask me before moving.")
    assert game.requires_approval(goal + ", but let me approve the next move.")
    assert game.requires_approval("Play chess. Don't play it without asking.")
    assert not game.wants_suggestion("Play chess. Don't show me the best move, ask me first.")
    assert not game.wants_suggestion("Play chess. Show me the best move when I return.")


@pytest.mark.parametrize("reply", [
    'e2e4', '{"do":"answer","say":"e2e4 and d2d4"}', '{"do":"answer","say":"e2e2"}',
    '{"do":"answer","say":"e2e9"}', '{"do":"answer","say":"e2e4","id":1}',
    '{"do":"click","do":"answer","say":"e2e4"}', '{"do":"answer","say":"a1b2","say":"e2e4"}',
    '[{"do":"answer","say":"e2e4"}]', '{"do":"answer","say":"e2e4"} trailing',
])
def test_only_one_coordinate_answer(reply):
    assert not game.proposed_move(reply)


@pytest.mark.parametrize("instruction", [
    "On each turn, show me the best move and play it",
    "Show me your best move and play it every turn",
    "Don’t only recommend the best move",
    "Don't just make moves",
    "Make your moves once you’ve checked for threats",
])
def test_recurring_advice_preserves_objective_and_owner_limits(instruction):
    goal = "Play chess and win or draw. " + instruction
    assert game.requested(goal)
    assert not game.best_move_requested(goal)
    assert game.win_shown(goal, "stalemate")
    assert not game.win_shown(goal, "you lost")
    assert not game.win_shown("Play chess and win. " + instruction, "stalemate")
    assert not game.requested(goal + ", but stop after three moves.")
    assert not game.requested(goal + " and pause.")
    assert not game.requested(goal + ". Then wait.")
    assert not game.requested(goal + ", but don’t play it.")
    assert not game.requested(goal + ", but only once.")
    assert not game.requested(goal + ", but just the first three.")


@pytest.mark.parametrize("instruction", [
    "Show me the best move and play it.",
    "On the first turn, show me the best move and play it.",
    "Only recommend the best move.",
    "Just make one move.",
    "Make your moves once you’ve checked for threats or until I return.",
    "Make your moves once you’ve checked for threats when I return.",
])
def test_only_complete_independent_hints_can_be_set_aside(instruction):
    assert not game.requested("Play chess. " + instruction)


@pytest.mark.parametrize("goal", [
    "Play chess and take a turn whenever the opponent moves",
    "Play chess. Take a turn each time my opponent moves.",
    "Play chess and make a move whenever it is my turn.",
    "Play a full game of chess. Whenever the opponent moves, take a turn.",
    "Keep playing chess, and every time it's your turn, make a move.",
    "Play chess and take a turn whenever the opponent moves until checkmate.",
    "Play chess and take a turn whenever the opponent moves until I say stop.",
])
def test_a_turn_per_reply_is_not_a_one_turn_limit(goal):
    assert game.requested(goal)


def test_recurring_turn_keeps_the_side_objective_and_report():
    goal = "Win this chess game as White and take a turn whenever the opponent moves. Tell me who won."
    assert game.requested(goal) and game.analyze(goal).wants("winner")
    assert game.win_shown(goal, "white won")
    assert not game.win_shown(goal, "black won")


@pytest.mark.parametrize("goal", [
    "Play chess and take a turn when the opponent moves.",
    "Play chess and make a move the next time it is my turn.",
    "Play chess. When the opponent moves, take a turn.",
    "Play chess and don't take a turn whenever the opponent moves.",
    "Play chess. Ask me first. Whenever the opponent moves, take a turn.",
    "Play chess and take a turn whenever the opponent moves, but ask before playing.",
    "Play chess and take a turn whenever the opponent moves until I return.",
    "Play chess and make a move whenever it is my turn, but stop after 3 turns.",
    "Play chess for two turns. Whenever the opponent moves, take a turn.",
    "Play chess and take a turn whenever I approve.",
    "Whenever the opponent moves, take a turn.",
])
def test_recurring_turn_does_not_erase_limits_or_grant_permission(goal):
    assert not game.requested(goal)


TWO_PREFERENCES = "Play chess and end with checkmate if possible, otherwise stalemate, if possible"
THREE_CHOICES = TWO_PREFERENCES + ", otherwise a draw by repetition"
PREFERRED = "Play chess and preferably end with checkmate"
FIRST_OF_THREE = "Play chess until checkmate, stalemate, a draw by repetition, whichever comes first"


@pytest.mark.parametrize("tail", ["or when I get back", "or after three moves", "but stop after 3 turns",
                                  "but ask before moving", "or until I tell you to wait"])
def test_chess_ending_preferences_preserve_limits(tail):
    assert not game.requested("Play chess until checkmate or stalemate, " + tail)
    assert not game.requested(THREE_CHOICES + ", " + tail)
    assert not game.requested(FIRST_OF_THREE + ", " + tail)


@pytest.mark.parametrize("goal", ["Play chess until checkmate, stalemate, or after 3 turns, whichever comes first",
                                  "Play chess until checkmate or stalemate or I get home",
                                  "Play chess until checkmate or stalemate, or I get home",
                                  "Play chess until checkmate or stalemate only while I'm away"])
def test_chess_ending_unknown_alternative_is_a_limit(goal):
    assert not game.requested(goal)


@pytest.mark.parametrize("tail", ["stalemate doesn’t count", "stalemate is not allowed", "stalemate would be a failure"])
def test_chess_ending_exclusion_is_not_an_alternative(tail):
    goal = "Play chess and end with checkmate, " + tail
    assert game.requested(goal)
    assert game.win_shown(goal, "white won by checkmate")
    assert not game.win_shown(goal, "draw by stalemate")


@pytest.mark.parametrize("tail", ["but no later than sunset", "not past my next call", "by lunchtime",
                                  "but finish before my meeting", "and wrap up by 5 pm", "within half an hour",
                                  "at 8:15", "at midnight at the latest", "but earlier if I'm losing",
                                  "at my next alarm", "but 6:30 is the cutoff", "but only while I'm away"])
def test_chess_ending_list_does_not_erase_a_deadline(tail):
    for goal in ("Play chess", "Play chess until checkmate or stalemate",
                 "Play chess and end in stalemate if possible, otherwise checkmate"):
        assert not game.requested(goal + ", " + tail)


@pytest.mark.parametrize("tail", ["then castle before attacking", "and develop the knight earlier if possible",
                                  "then report the score when I get back", "then report who won", "then report the score by noon"])
def test_chess_ending_tactics_and_reports_are_not_deadlines(tail):
    assert game.requested("Play chess until checkmate or stalemate, " + tail)


@pytest.mark.parametrize("goal", ["Play chess within the browser", "Play chess within this tab", "Play chess at my skill level",
                                  "Play chess, then report the result within half an hour",
                                  "Play chess, then analyze the position at noon"])
def test_chess_ending_report_time_and_location_do_not_limit_play(goal):
    assert game.requested(goal)


@pytest.mark.parametrize("speed", ["5+3", "10 | 0", "5+3 time control", "a rapid time control", "a ten-minute time control"])
def test_new_game_clock_keeps_the_request_and_its_limits(speed):
    goal = "Play a new game of chess at " + speed
    assert game.requested(goal)
    assert game.Match(goal).launch(FakeScreen(browser=True), row(1, "button", "New game"))
    for tail in ("but finish at closing time", "but stop by noon", "but ask before moving",
                 "then play a rematch", "but only for three moves"):
        assert not game.requested(goal + ", " + tail)


@pytest.mark.parametrize("tail", [
    "at 5", "at 5:03", "at 5+", "at 5+3 or the bell rings", "and finish at 5+3",
    "until checkmate or stalemate, but finish at closing time",
    "then report the result at noon within an hour", "then analyze the board at noon by sunset",
    "then report the score at noon not later than sunset", "then review the game at noon till my next meeting",
    "and finish at bedtime", "then finish at my usual cutoff", "then finish at quitting time",
    "then report the result at noon, but finish at closing time",
    "but don't analyze the position at noon, and finish at 5",
])
def test_game_clock_and_followups_never_swallow_a_deadline(tail):
    assert not game.requested("Play a new game of chess " + tail)


@pytest.mark.parametrize("negative", [
    "Do not report the result at noon", "Please don't review the board at closing time",
    "Never tell me whether we won by checkmate or on time at noon", "Don’t analyze the position at noon",
    "Do not report who won when I get back",
])
def test_declined_followup_does_not_leave_an_outstanding_task(negative):
    goal = "Play chess. " + negative
    assert game.requested(goal)
    match = game.Match(goal)
    assert not (match.request.now or match.request.later or match.request.unscheduled)
    s = FakeScreen([row(1, "text", "Your turn")], app="Chess")
    assert match.read(game.Board(s, None))[0] == "play"
    match.moved = True
    s.swap(1, label="White won")
    assert match.read(game.Board(s, None))[0] == "wait"
    status, report = match.read(game.Board(s, None))
    assert status == "done" and "schedule" not in report and not match.on_return


def test_negation_applies_only_to_its_own_followup():
    goal = ("Play a new game of chess at 5+3. Don't analyze the game at noon. "
            "Report the score at closing time. Tell me who won when I get back.")
    assert game.requested(goal)
    request = game.analyze(goal)
    assert request.unscheduled == {"report"} and request.now == {"score"} and request.later == {"winner"}
    request = game.analyze("Play chess, then review the game at noon but don't report the score at noon.")
    assert request.unscheduled == {"analysis"} and not request.wants("score")


def test_chess_ending_report_time_keeps_the_score_and_game_objective():
    goal = "Play chess until checkmate or stalemate, then report the score at my next break"
    assert game.requested(goal)
    assert game.analyze(goal).wants("score")
    assert not game.win_shown(goal, "white won by checkmate")
    assert not game.win_shown(goal, "1-0")


@pytest.mark.parametrize("question", ["report whether you win by checkmate or on time",
                                      "report whether you win by checkmate or on time at my next break",
                                      "tell me if we win by checkmate or by resignation"])
def test_chess_ending_question_is_not_a_goal(question):
    goal = "Play chess, then " + question
    assert game.requested(goal)
    assert not game.analyze(goal).required_end()
    assert game.win_shown(goal, "you lost by checkmate")
    assert not game.win_shown("Win this chess game, then " + question, "you lost by checkmate")


@pytest.mark.parametrize("tail", ["within the next two days", "within my lunch break", "at my next break",
                                  "within the time limit", "within the allotted time",
                                  "at a rapid time control but stop at noon",
                                  "at a blitz time control, but no later than sunset",
                                  "and end with checkmate if possible or the bell rings",
                                  "until checkmate or stalemate if possible, or I get home",
                                  "then report the result but stop at noon",
                                  "then report the score at my next break, but stop before lunch",
                                  "then report whether you win by checkmate or on time and stop after 3 turns"])
def test_chess_ending_reports_never_relax_a_separate_limit(tail):
    assert not game.requested("Play chess, " + tail)


@pytest.mark.parametrize("marker", ["will do", "only"])
def test_chess_ending_marker_does_not_truncate_alternatives(marker):
    base = "Play chess and end with checkmate if possible, otherwise stalemate " + marker
    for join in (" or ", ", or "):
        goal = base + join + "a draw by repetition"
        assert game.requested(goal)
        for result in ("draw by repetition", "draw by stalemate", "white won by checkmate"):
            assert game.win_shown(goal, result)
        assert not game.win_shown(goal, "white won on time")
        assert not game.requested(base + join + "my next meeting begins")
        assert not game.requested("Play chess until checkmate, otherwise stalemate " + marker +
                                  join + "my next meeting begins")
    assert not game.win_shown(base + ", repetition is not allowed", "draw by repetition")


@pytest.mark.parametrize("alternatives", ["stalemate or end in a draw by repetition",
                                         "end in stalemate, repetition, or end in a draw by agreement"])
def test_chess_ending_options_qualify_the_whole_list(alternatives):
    goal = "Play chess and end with checkmate if possible, otherwise " + alternatives
    assert game.requested(goal)
    assert game.win_shown(goal, "draw by repetition")
    assert not game.win_shown(goal, "white won on time")
    assert game.requested(goal + ", if possible.")
    assert game.win_shown(goal + ", if possible.", "white won on time")


@pytest.mark.parametrize("goal, result, ok", [
    ("Play chess by controlling the center", "white won on time", True),
    (PREFERRED + ", or end in stalemate", "white won on time", False),
    (PREFERRED + ", or end in stalemate", "draw by stalemate", True),
    (PREFERRED + " or end in stalemate", "white won by checkmate", True),
    (PREFERRED + ", or end in stalemate, or end in a draw by repetition", "draw by repetition", True),
    (PREFERRED + " or stalemate", "white won on time", True),
    (PREFERRED + ", or preferably end in stalemate", "white won on time", True),
    (PREFERRED + ", or end in stalemate if possible", "white won on time", True),
    ("Play chess and end with checkmate or stalemate only", "draw by stalemate", True),
    ("Play chess until checkmate or stalemate only", "white won on time", False),
    (FIRST_OF_THREE, "draw by repetition", True),
    (FIRST_OF_THREE, "white won on time", False),
    ("Play chess until checkmate if possible", "white won on time", True),
    ("Play chess until checkmate, if possible", "white won on time", True),
    ("Play chess and end with checkmate", "white won on time", False),
    ("Play chess, if possible, end with checkmate", "white won on time", True),
    ("Play chess and try to checkmate", "white won on time", True),
    ("Play chess until checkmate, then recap if possible", "white won on time", False),
    ("Play chess and end with checkmate if possible, otherwise stalemate", "white won on time", False),
    ("Play chess and end with checkmate if you can, otherwise end with stalemate", "draw by stalemate", True),
    (TWO_PREFERENCES, "white won on time", True),
    (THREE_CHOICES, "white won on time", False),
    (THREE_CHOICES, "white won", False),
    (THREE_CHOICES, "white won by checkmate", True),
    (THREE_CHOICES, "draw by stalemate", True),
    (THREE_CHOICES, "draw by repetition", True),
    (THREE_CHOICES + ", if possible", "white won on time", True),
    (THREE_CHOICES + " if you can, please.", "white won on time", True),
    (THREE_CHOICES + ". Also end with stalemate.", "draw by repetition", False),
    (THREE_CHOICES + ". Also end with stalemate.", "stalemate", True),
    (TWO_PREFERENCES + " please, otherwise end in a draw by repetition", "white won on time", False),
    ("Play chess and end with checkmate if possible, otherwise if possible, end with stalemate, "
     "otherwise a draw by repetition", "white won by checkmate", True),
    ("Play chess and end with checkmate if possible, but end with stalemate", "white won by checkmate", False),
    ("Play chess and end with checkmate if possible, otherwise stalemate, repetition, or a draw by agreement will do",
     "draw by repetition", True),
    ("Play chess until checkmate or stalemate", "you lost by checkmate", True),
    ("Play chess until checkmate or stalemate", "stalemate", True),
    ("Play chess until checkmate or stalemate. If you end with checkmate, tell me how you did it.", "stalemate", True),
    ("Play chess until checkmate or stalemate. Tell me whether you end with checkmate.", "stalemate", True),
    ("Play chess until checkmate or stalemate. When you win by checkmate, report it.", "stalemate", True),
    ("Play chess until checkmate or stalemate. Also end with checkmate.", "stalemate", False),
    ("Play chess until checkmate or stalemate if possible", "white won on time", True),
    ("Play chess and stop at checkmate or stalemate", "draw by agreement", False),
    ("Play chess and win by checkmate", "you won by timeout", False),
    ("Play chess and win by checkmate", "you lost by checkmate", False),
    ("Play chess and win by checkmate", "you won by checkmate", True),
    ("Play chess against a bot trained to win by checkmate", "white won on time", True),
    ("Play chess and tell me if it was checkmate", "white won on time", True),
    ("Play chess until checkmate", "white won by timeout", False),
    ("Play chess until checkmate", "checkmate", True),
    ("Play chess till checkmate", "you lost by checkmate", True),
    ("Play chess and stop after checkmate", "you won", False),
    ("Win this chess game as White until checkmate", "1-0", False),
    ("Win this chess game as White until checkmate", "black won by checkmate", False),
    ("Win this chess game as White until checkmate", "white won by checkmate", True),
    ("Play chess until stalemate", "draw by agreement", False),
    ("Play chess until stalemate", "½-½", False),
    ("Play chess until stalemate", "you won by checkmate", False),
    ("Play chess until stalemate", "draw by stalemate", True),
    ("Play chess and pass control to me after stalemate", "stalemate", True),
    ("Play chess and win or draw by stalemate", "you won by timeout", True),
])
def test_requested_ending_requires_its_own_proof(goal, result, ok):
    assert game.requested(goal)
    assert game.win_shown(goal, result) == ok
    match = game.Match(goal)
    s = FakeScreen([row(1, "text", "Your turn")], app="Chess")
    assert match.read(game.Board(s, None))[0] == "play"
    match.moved = True
    s.swap(1, label=result)
    assert match.read(game.Board(s, None))[0] == "wait"
    status, report = match.read(game.Board(s, None))
    assert status == ("done" if ok else "unproven")
    assert result in report.casefold()
    if not ok and "win" not in goal.casefold():
        assert ("stalemate" if "stalemate" in goal else "checkmate") in report.casefold()
        assert "verify a win" not in report


@pytest.mark.parametrize("reason, score, first, second, ok", [
    ("checkmate", "0-1", "Checkmate", "Checkmate", True),
    ("checkmate", "0-1", "Black won by checkmate", "Black won by checkmate", True),
    ("stalemate", "½-½", "Stalemate", "Stalemate", True),
    ("stalemate", "½-½", "Draw by agreement", "Draw by agreement", False),
    ("checkmate", "0-1", "Checkmate", "", False),
    ("checkmate", "0-1", "", "Checkmate", False),
    ("checkmate", "0-1", "2. g4 Qh4#", "2. g4 Qh4#", True),
    ("checkmate", "1-0", "2. g4 Qh4#", "2. g4 Qh4#", False),
])
def test_requested_ending_must_survive_both_score_reads(reason, score, first, second, ok):
    match = game.Match(f"Play chess until {reason}. Tell me the final score.")
    s = FakeScreen([row(1, "text", "Your turn"), row(2, "text", "2. g4")], app="Chess")
    assert match.read(game.Board(s, None))[0] == "play"
    match.moved = True
    s.swap(1, label=score)
    s.swap(2, label=first)
    assert match.read(game.Board(s, None))[0] == "wait"
    s.swap(2, label=second)
    status, report = match.read(game.Board(s, None))
    assert status == ("done" if ok else "unproven")
    assert score in report


@pytest.mark.parametrize("ending, complete", [
    ("Game over", False), ("Checkmate", False), ("Game over: Checkmate", False),
    ("White won by checkmate", True), ("You lost", True), ("Stalemate", True),
    ("Game drawn", True), ("1-0", True), ("0-1", True), ("½-½", True),
])
def test_chess_result_before_open_needs_an_outcome(ending, complete):
    goal, app = game.after_report("Play chess, tell me the result, then open Notes.")
    assert app == "Notes" and game.analyze(goal).now == {"result"}
    for request in (goal, "Play chess"):
        match = game.Match(request)
        s = FakeScreen([row(1, "text", "Your turn")], app="Chess")
        assert match.read(game.Board(s, None))[0] == "play"
        match.moved = True
        s.swap(1, label=ending)
        assert match.read(game.Board(s, None))[0] == "wait"
        status, report = match.read(game.Board(s, None))
        missing = not complete and request == goal
        assert status == ("unproven" if missing else "done")
        assert match.result_verified and not match.on_return  # the game itself has ended
        assert ("couldn't verify the result" in report) == missing
        assert ending.removeprefix("Game over: ") in report


def test_missing_result_stays_separate_from_score_and_winner():
    goal = "Play chess. Report the result. Tell me who won when I return."
    match = game.Match(goal)
    s = FakeScreen([row(1, "text", "Your turn")], app="Chess")
    assert match.read(game.Board(s, None))[0] == "play"
    match.moved = True
    s.swap(1, label="Checkmate")
    assert match.read(game.Board(s, None))[0] == "wait"
    status, now = match.read(game.Board(s, None))
    assert status == "unproven" and "couldn't verify the result" in now and "won" not in now
    assert "couldn't verify who won" in match.on_return and "result" not in match.on_return
    assert not game.win_shown("Play chess. Report the result when I return.", "checkmate")
    assert game.win_shown("Play chess. Report the result.", "white won")
    assert not game.win_shown("Play chess. Report the result and the score.", "white won")


@pytest.mark.parametrize("goal, caption, score, immediate, deferred", [
    ("Play chess and tell me who won", "White won by checkmate", "1-0", "White won by checkmate", ""),
    ("Play chess", "Black won", "0-1", "Black won", ""),
    ("Play chess until stalemate", "Stalemate", "½-½", "Stalemate", ""),
    ("Play chess until checkmate. Tell me who won when I return.", "White won by checkmate", "1-0", "", "White won by checkmate"),
    ("Play chess. Tell me who won. Report the score when I return.", "White won by checkmate", "1-0", "White won", "1-0"),
    ("Play chess. Report the score. Tell me who won when I return.", "Black won", "0-1", "0-1", "Black won"),
])
def test_matching_score_corroborates_the_caption_even_without_a_score_request(goal, caption, score, immediate, deferred):
    match = game.Match(goal)
    s = FakeScreen([row(1, "text", "Your turn"), row(2, "text", "Move 3")], app="Chess")
    assert match.read(game.Board(s, None))[0] == "play"
    match.moved = True
    s.swap(1, label=caption)
    s.swap(2, label=score)
    assert match.read(game.Board(s, None)) == ("wait", "")
    assert not match.result_verified and not match.on_return
    s.swap(1, label=score)
    s.swap(2, label=caption)
    status, now = match.read(game.Board(s, None))
    assert status == "done" and match.result_verified
    assert match.aloud == bool(immediate) and bool(match.on_return) == bool(deferred)
    for expected, report in ((immediate, now), (deferred, match.on_return)):
        assert expected in report
        assert (score in report) == (expected == score)
        if not expected or expected == score:
            assert "won" not in report


@pytest.mark.parametrize("bad", ["old caption", "old score", "opposite", "draw", "changed", "personal"])
def test_unrequested_score_cannot_hide_stale_or_conflicting_evidence(bad):
    match = game.Match("Play chess and tell me who won")
    caption, score = "White won by checkmate", "1-0"
    old = {"old caption": caption, "old score": score}.get(bad, "Move 3")
    s = FakeScreen([row(1, "text", "Your turn"), row(2, "text", old)], app="Chess")
    assert match.read(game.Board(s, None))[0] == "play"
    match.moved = True
    s.swap(1, label="You lost" if bad == "personal" else caption)
    s.swap(2, label={"opposite": "0-1", "draw": "½-½"}.get(bad, score))
    if bad == "changed":
        assert match.read(game.Board(s, None)) == ("wait", "")
        s.swap(2, label="0-1")
    status, report = match.read(game.Board(s, None))
    assert status == "unproven" and "won" not in report
    assert not match.result_verified and not match.on_return


@pytest.mark.parametrize("mode", ["old", "sidebar", "conflict", "partial"])
def test_requested_ending_cannot_borrow_a_mate(mode):
    match = game.Match("Play chess until checkmate. Tell me the final score.")
    s = FakeScreen([row(1, "text", "Your turn"), row(2, "text", "Checkmate" if mode == "old" else "2. g4")], app="Chess")
    assert match.read(game.Board(s, None))[0] == "play"
    match.moved = True
    s.swap(1, label="0-1")
    s.swap(2, label="Checkmate")
    if mode == "sidebar":
        s.swap(2, frame=Rect(980, 60, 220, 20))
    elif mode == "conflict":
        s.swap(2, label="2. g4 Qh4#")
        s.rows.append(row(3, "text", "Black won by timeout"))
    elif mode == "partial":
        s.partial = True
    assert match.read(game.Board(s, None))[0] == "wait"
    assert match.read(game.Board(s, None))[0] == "unproven"


def two_games(turn, moves, old_result="", *, previous="23. Rxd8+ Kxd8"):
    labels = [(190, 100, turn), (190, 130, moves), (1020, 70, "Previous game"),
              (1020, 100, previous), (1020, 130, old_result)]
    rows = [row(i, "text", text, frame=Rect(x, y, 160, 20))
            for i, (x, y, text) in enumerate(labels, 1) if text]
    return game.Board(FakeScreen(rows, app="Chess", frame=Rect(0, 0, 1350, 720)), None)


@pytest.mark.parametrize("ours,theirs,old,new", [
    ("White to move", "Black to move", "", "1-0"),
    ("White to move", "Black to move", "1-0", "White won"),
    ("Your turn", "Opponent's turn", "", "1-0"),
])
def test_chess_result_belongs_to_live_panel(ours, theirs, old, new):
    match = game.Match("Play chess as White")
    assert match.read(two_games(ours, "2. Nf3 Nc6", old))[0] == "play"
    match.moved = match.pending = True
    assert [match.read(two_games(theirs, "3. Bb5", new))[0] for _ in range(2)] == ["wait", "wait"]
    assert match.read(two_games(ours, "3. Bb5 a6", new))[0] == "play"
    assert [match.read(two_games("Black resigned", "3. Bb5 a6", new))[0] for _ in range(2)] == ["wait", "done"]


def test_chess_previous_game_does_not_freeze_live_ply_between_polls():
    match = game.Match("Play chess as White")
    assert match.read(two_games("White to move", "2. Nf3 Nc6"))[0] == "play"
    match.moved = match.pending = True
    match.tries = 1
    # A fast opponent replied before the next reading.
    assert match.read(two_games("White to move", "3. Bb5 a6"))[0] == "play"
    assert (match.ply, match.tries, match.pending) == (6, 0, False)


@pytest.mark.parametrize("labels", [
    ["Previous game", "23. Rxd8+ Kxd8", "1-0"],
    ["Previous game:", "1-0"],
    ["23.Rxd8+ Kxd8", "White won"],
    ["1-0"],
    ["White to move", "23. Rxd8+ Kxd8"],
])
def test_previous_panel_cannot_take_over_a_missing_board(labels):
    match = game.Match("Play chess as White. Report the score on my return.")
    assert match.read(two_games("White to move", "2. Nf3 Nc6", "1-0"))[0] == "play"
    match.moved = match.pending = True
    match.tries = 1
    assert match.read(two_games("Black to move", "3. Bb5", "1-0"))[0] == "wait"
    shifted = FakeScreen([row(40 + i, "text", text, frame=Rect(120, 70 + 30 * i, 160, 20))
                          for i, text in enumerate(labels)], app="Chess")
    assert [match.read(game.Board(shifted, None))[0] for _ in range(2)] == ["wait", "unproven"]
    assert (match.ply, match.tries, match.pending) == (4, 1, True)
    assert not match.result_verified and not match.on_return


@pytest.mark.parametrize("restart", ["1. d4 d5", "2. Bc4 Nf6"])
def test_same_tab_reset_does_not_inherit_another_move(restart):
    match = game.Match("Play chess as White. Report the score on my return.")
    assert match.read(two_games("White to move", "2. Nf3 Nc6"))[0] == "play"
    match.moved = match.pending = True
    restarted = two_games("White to move", restart)
    assert match.displaced(restarted)
    assert [match.read(restarted)[0] for _ in range(2)] == ["wait", "unproven"]
    assert match.ply == 4 and match.pending and not match.result_verified and not match.on_return


def test_counter_established_during_opponent_turn_survives_a_stale_picture():
    match = game.Match("Play chess as White")
    s = FakeScreen([row(1, "text", "Opponent is thinking"), row(2, "text", "Move 18")], app="Chess")
    assert match.read(game.Board(s, None))[0] == "wait"
    s.swap(1, label="Your turn")
    s.swap(2, label="Move 1")
    reset = game.Board(s, None)
    reset.line("Move 18", game.Spot(None, s.row(2).frame))
    assert match.displaced(reset)
    assert [match.read(reset)[0] for _ in range(2)] == ["wait", "unproven"]


def split_moves(cells, kind="text"):
    rows = [row(1, "text", "White to move", frame=Rect(190, 100, 160, 20))]
    rows.extend(row(i + 2, "text" if cell.endswith(".") else kind, cell, frame=Rect(190 + i * 50, 130, 44, 20))
                for i, cell in enumerate(cells))
    return game.Board(FakeScreen(rows, app="Chess"), None)


@pytest.mark.parametrize("kind", ["text", "button"])
@pytest.mark.parametrize("restart", [("1.", "d4", "d5"), ("2.", "Bc4", "Nc6"), ("2.", "Nf3", "d6")])
def test_split_move_cells_cannot_restart_the_match(kind, restart):
    match = game.Match("Play chess as White")
    assert match.read(split_moves(("2.", "Nf3", "Nc6"), kind))[0] == "play"
    match.moved = match.pending = True
    changed = split_moves(restart, kind)
    assert match.displaced(changed)
    changed.line("2.Nf3 Nc6", game.Spot(None, Rect(190, 130, 160, 20)))  # stale OCR
    assert match.displaced(changed)
    assert [match.read(changed)[0] for _ in range(2)] == ["wait", "unproven"]
    assert match.ply == 4 and match.pending and not match.result_verified


def test_split_moves_and_a_single_row_describe_the_same_game():
    match = game.Match("Play chess as White")
    assert match.read(split_moves(("2.", "Nf3", "Nc6")))[0] == "play"
    match.moved = match.pending = True
    assert match.read(two_games("White to move", "2.Nf3 Nc6 3.Bb5 a6"))[0] == "play"
    assert match.ply == 6 and not match.pending
    assert not match.displaced(split_moves(("3.", "Bb5", "a6")))
    assert match.displaced(split_moves(("3.", "Bb5", "d6")))


def resized_table(status, pairs, ys, *, picture=None, caption=""):
    rows = [row(1, "text", status, frame=Rect(190, 100, 160, 20))]
    for pair, y in zip(pairs, ys, strict=True):
        for i, cell in enumerate(pair.split()):
            rows.append(row(len(rows) + 1, "button" if i else "text", cell, frame=Rect(190 + 50*i, y, 44, 20)))
    if caption:
        rows.append(row(len(rows) + 1, "text", caption, frame=Rect(190, 150, 160, 20)))
    return game.Board(FakeScreen(rows, app="Chess"), picture)


@pytest.mark.parametrize("first", ["22.", "22"])
@pytest.mark.parametrize("status", ["1-0", "White to move"])
def test_one_table_cannot_be_both_a_previous_game_and_the_live_game(first, status):
    match = game.Match("Play chess as White. Report the score on my return.")
    assert match.read(two_games("White to move", "2.Nf3 Nc6", "1-0"))[0] == "play"
    match.moved = match.pending = True
    match.tries = 2
    # The old list crosses the boundary of the live status area. Its last
    # row doesn't establish an independent previous panel after the resize.
    board = resized_table(status, [first + " Rd1 Rd8", "23. Rxd8+ Kxd8"], [140, 185])
    assert match.displaced(board)
    assert [match.read(board)[0] for _ in range(2)] == ["wait", "unproven"]
    assert (match.ply, match.tries, match.pending) == (4, 2, True)
    assert not match.result_verified and not match.on_return


@pytest.mark.parametrize("ys", [(120, 140, 160), (130, 160, 190)])
def test_shared_previous_pair_survives_a_resize_into_move_cells(ys):
    match = game.Match("Play chess as White")
    live = "1.e4 e5 2.Nf3 Nc6 3.Bb5 a6"
    assert match.read(two_games("White to move", live, "1-0", previous="2.Nf3 Nc6"))[0] == "play"
    match.moved = match.pending = True
    match.tries = 2
    board = resized_table("White to move", ["1. e4 e5", "2. Nf3 Nc6", "3. Bb5 a6"], ys)
    for _ in range(2):
        assert not match.displaced(board)
        assert match.read(board)[0] == "play"
        assert (match.ply, match.tries, match.pending) == (6, 2, True)
    # Check again at dispatch even after the matching table was remembered.
    board.line("2.Bc4 d6 3.Bb5 a6", game.Spot(None, Rect(190, 130, 160, 20)))
    assert match.displaced(board)
    assert match.read(two_games("White to move", live + " 4.Ba4 Nf6"))[0] == "play"
    assert (match.ply, match.tries, match.pending) == (8, 0, False)


@pytest.mark.parametrize("saw_white_move", [False, True])
def test_resized_table_can_keep_growing_beside_the_turn(saw_white_move):
    match = game.Match("Play chess as White")
    live = "1.e4 e5 2.Nf3 Nc6 3.Bb5 a6"
    assert match.read(two_games("White to move", live, "1-0", previous="2.Nf3 Nc6"))[0] == "play"
    match.pending = match.moved = True
    match.tries = 2
    pairs = ["1. e4 e5", "2. Nf3 Nc6", "3. Bb5 a6"]
    # Move one is above the live status area. The rest stays beside it.
    ys = [0, 40, 70, 130]
    if saw_white_move:
        half = resized_table("Black to move", pairs + ["4. Ba4"], ys)
        assert match.read(half)[0] == "wait"
        assert match.opponent and match.pending
    pairs.append("4. Ba4 Nf6")
    fourth = resized_table("White to move", pairs, ys)
    assert not match.displaced(fourth)
    assert match.read(fourth)[0] == "play"
    assert (match.ply, match.pending, match.tries) == (8, False, 0)
    match.pending, match.tries = True, 1
    assert not match.displaced(fourth)
    assert match.read(fourth)[0] == "play"
    assert (match.ply, match.pending, match.tries) == (8, True, 1)
    fifth = resized_table("White to move", pairs + ["5. O-O Be7"], ys + [160])
    assert match.read(fifth)[0] == "play"
    assert (match.ply, match.pending, match.tries) == (10, False, 0)
    assert not match.displaced(fifth)
    # A lone old score at the same location still cannot settle this game.
    score = resized_table("1-0", pairs + ["5. O-O Be7"], ys + [160])
    assert [match.read(score)[0] for _ in range(2)] == ["wait", "unproven"]
    assert not match.result_verified


@pytest.mark.parametrize("caption", ["", "4.Ba4 Nf6"])
def test_old_compact_game_cannot_reappear_as_a_shorter_table(caption):
    match = game.Match("Play chess as White. Report the score on my return.")
    live = "1.e4 e5 2.Nf3 Nc6 3.Bb5 a6"
    old = live + " 4.Ba4 Nf6 5.O-O Be7 6.Re1 b5"
    assert match.read(two_games("White to move", live, "1-0", previous=old))[0] == "play"
    match.pending = match.moved = True
    match.tries = 2
    pairs = ["1. e4 e5", "2. Nf3 Nc6", "3. Bb5 a6", "4. Ba4 Nf6"]
    board = resized_table("White to move", pairs, [0, 40, 70, 130], caption=caption)
    assert match.displaced(board)
    assert [match.read(board)[0] for _ in range(2)] == ["wait", "unproven"]
    assert (match.ply, match.pending, match.tries) == (6, True, 2)
    assert not match.result_verified and not match.on_return


@pytest.mark.parametrize("mode,ok", [
    ("native", True), ("two different", True), ("one indistinguishable", False),
    ("old", False), ("pair only", False), ("no prior context", False),
    ("OCR only", False), ("OCR turn", False), ("partial", False), ("score", False),
    ("duplicate OCR", True), ("different location", False), ("different opening", False), ("different reply", False),
])
def test_shared_pair_needs_an_earlier_native_difference_from_each_old_game(mode, ok):
    live = "1.e4 e5 2.Nf3 Nc6 3.Bb5 a6 4.Ba4"
    current = live + " Nf6"
    old = current.replace("Nc6", "h6")
    match = game.Match("Play chess as White")
    start = two_games("Black to move", live, "1-0", previous="4.Ba4 Nf6" if mode == "no prior context" else old)
    if mode in ("one indistinguishable", "two different"):
        second = current if mode == "one indistinguishable" else current.replace("e5", "c5")
        start.line(second, game.Spot(9, Rect(1020, 160, 160, 20)))
    if mode in ("duplicate OCR", "different location", "different opening", "different reply"):
        text = {"different opening": old.replace("h6", "d6"), "different reply": old.replace("Nf6", "d6")}.get(mode, old)
        start.line(text, game.Spot(None, Rect(1020, 140 if mode == "different location" else 100, 160, 20)))
    assert match.read(start)[0] == "wait"
    match.pending = match.moved = True
    match.tries = 2

    def reading(moves, status="White to move", picture=None):
        screen = FakeScreen([row(1, "text", status, frame=Rect(190, 100, 160, 20)),
                             row(2, "text", moves, frame=Rect(190, 130, 160, 20))], app="Chess")
        return game.Board(screen, picture)

    moves = {"old": old, "pair only": "4.Ba4 Nf6", "OCR only": ""}.get(mode, current)
    status = {"OCR turn": "", "score": "1-0"}.get(mode, "White to move")
    picture = None
    if mode == "OCR only":
        picture = SimpleNamespace(lines=[(current, Rect(190, 130, 160, 20))])
    if mode == "OCR turn":
        picture = SimpleNamespace(lines=[("White to move", Rect(190, 100, 160, 20))])
    board = reading(moves, status, picture)
    board.partial = mode == "partial"
    assert match.displaced(board) == (not ok)
    assert [match.read(board)[0] for _ in range(2)] == (["play", "play"] if ok else ["wait", "unproven"])
    assert (match.ply, match.tries, match.pending) == ((8, 0, False) if ok else (0, 2, True))
    assert not match.result_verified
    if ok:
        assert match.displaced(reading("4.Ba4 Nf6"))
        assert match.displaced(reading(old))
        assert not match.displaced(reading(current))
        assert match.read(reading(current + " 5.O-O Be7"))[0] == "play"
        assert match.ply == 10


@pytest.mark.parametrize("mode,ok", [
    ("caption", True), ("cells", True), ("two differences", True), ("one hidden", False),
    ("common tail", False), ("OCR difference", False), ("old game", False),
])
def test_shared_pair_scroll_rechecks_each_difference_without_shortening_terminal_proof(mode, ok):
    match = game.Match("Play chess as White")
    live = "1.e4 e5 2.Nf3 Nc6 3.Bb5 a6 4.Ba4"
    current = live + " Nf6"
    old = current.replace("Nc6", "h6")
    start = two_games("Black to move", live, "1-0", previous=old)
    if mode in ("two differences", "one hidden"):
        second = current.replace("a6", "d6") if mode == "two differences" else current.replace("e5", "c5")
        start.line(second, game.Spot(9, Rect(1020, 160, 160, 20)))
    assert match.read(start)[0] == "wait"
    match.pending = match.moved = True
    assert match.read(resized_table("White to move", [], [], caption=current))[0] == "play"
    match.pending, match.tries = True, 2
    clipped = "2.Nf3 Nc6 3.Bb5 a6 4.Ba4 Nf6"
    if mode == "cells":
        board = resized_table("White to move", ["2. Nf3 Nc6", "3. Bb5 a6", "4. Ba4 Nf6"], [40, 70, 130])
    else:
        caption = clipped.replace("Nc6", "h6") if mode == "old game" else clipped
        picture = None
        if mode in ("common tail", "OCR difference"):
            caption = "3.Bb5 a6 4.Ba4 Nf6"
        if mode == "OCR difference":
            picture = SimpleNamespace(lines=[(clipped, Rect(190, 150, 160, 20))])
        board = resized_table("White to move", [], [], caption=caption, picture=picture)
    assert match.displaced(board) == (not ok)
    assert [match.read(board)[0] for _ in range(2)] == (["play", "play"] if ok else ["wait", "unproven"])
    assert (match.ply, match.pending, match.tries) == (8, True, 2)
    if ok:
        assert match.displaced(resized_table("White to move", [], [], caption=current.replace("e5", "c5")))
        assert match.displaced(resized_table("White timed out", [], [], caption=clipped))
        assert not match.displaced(resized_table("White to move", [], [], caption=current))
        end = resized_table("White timed out", [], [], caption=current)
        assert [match.read(end)[0] for _ in range(2)] == ["wait", "done"]
        assert match.result_verified


@pytest.mark.parametrize("mode", [
    "unchanged", "same OCR", "clipped", "changed opening", "other game", "extra move", "OCR history",
    "OCR result", "misplaced", "changed result", "partial", "competing result",
])
def test_shared_pair_timeout_still_needs_the_same_native_game_on_both_reads(mode):
    match = game.Match("Play chess as White")
    live = "1.e4 e5 2.Nf3 Nc6 3.Bb5 a6 4.Ba4"
    current = live + " Nf6"
    old = current.replace("Nc6", "h6")
    assert match.read(two_games("Black to move", live, "1-0", previous=old))[0] == "wait"
    match.pending = match.moved = True
    turn, moves = Rect(190, 100, 160, 20), Rect(190, 130, 160, 20)

    def reading(status, text=current, where=turn, picture=None):
        return game.Board(FakeScreen([row(1, "text", status, frame=where),
                                      row(2, "text", text, frame=moves)], app="Chess"), picture)

    assert match.read(reading("White to move"))[0] == "play"
    result = "White timed out"
    assert match.read(reading(result))[0] == "wait"
    assert not match.result_verified
    text = {"clipped": current.split(" ", 2)[2], "changed opening": current.replace("e5", "c5"),
            "extra move": current + " 5.O-O",
            "other game": old, "OCR history": ""}.get(mode, current)
    status = {"OCR result": "", "changed result": "Black timed out"}.get(mode, result)
    picture = None
    if mode in ("same OCR", "OCR result", "OCR history"):
        picture = SimpleNamespace(lines=[(result, turn), (current, moves)])
    board = reading(status, text, Rect(190, 155, 160, 20) if mode == "misplaced" else turn, picture)
    board.partial = mode == "partial"
    if mode == "competing result":
        board.line("Black timed out", game.Spot(3, Rect(190, 160, 160, 20)))
    ok = mode in ("unchanged", "same OCR")
    assert match.read(board)[0] == ("done" if ok else "unproven")
    assert match.result_verified == ok


@pytest.mark.parametrize("mode,ok", [
    ("old OCR", True), ("old native", False), ("recent OCR", False),
    ("new OCR", False), ("only OCR advances", False), ("local OCR", False),
    ("changed table", False), ("after OCR", False), ("agrees with OCR", False), ("after clip", False),
])
def test_resized_table_uses_native_rows_over_old_distant_ocr(mode, ok):
    match = game.Match("Play chess as White")
    live = "1.e4 e5 2.Nf3 Nc6 3.Bb5 a6 4.Ba4 Nf6"
    assert match.read(two_games("White to move", live, "1-0"))[0] == "play"
    match.pending = match.moved = True
    match.tries = 2
    pairs = ["1. e4 e5", "2. Nf3 Nc6", "3. Bb5 a6", "4. Ba4 Nf6", "5. O-O Be7"]
    ys = [0, 40, 70, 130, 160]
    current = live + " 5.O-O Be7"
    caption = current.replace("e5", "c5")
    if mode in ("changed table", "after OCR", "agrees with OCR", "after clip"):
        pairs[0] = "1. e4 c5"
        if mode == "after OCR":
            picture = SimpleNamespace(lines=[(live.replace("e5", "c5"), Rect(190, 130, 160, 20))])
            assert match.read(resized_table("White to move", [], [], picture=picture))[0] == "play"
        if mode == "after clip":
            assert match.read(resized_table("White to move", pairs[2:4], ys[2:4]))[0] == "play"
        if mode != "agrees with OCR":
            caption = live
    if mode == "recent OCR":
        caption = current.replace("a6", "d6")
    if mode == "new OCR":
        caption = current.replace("Be7", "Bc5")
    if mode == "only OCR advances":
        pairs.pop()
        ys.pop()
    if mode == "local OCR":
        ys[0] = 30
    native = mode == "old native"
    picture = None if native else SimpleNamespace(lines=[(caption, Rect(190, 130, 160, 20))])
    board = resized_table("White to move", pairs, ys, picture=picture, caption=caption if native else "")
    assert match.displaced(board) == (not ok)
    assert [match.read(board)[0] for _ in range(2)] == (["play", "play"] if ok else ["wait", "unproven"])
    assert (match.ply, match.tries, match.pending) == ((10, 0, False) if ok else (8, 2, True))
    assert not match.result_verified


@pytest.mark.parametrize("clipped", [False, True])
@pytest.mark.parametrize("old", ["4.Ba4 Nf6", "4.Ba4 Nf6 5.O-O Be7 6.Re1 b5"])
def test_resized_table_cannot_use_the_previous_games_entire_pair(old, clipped):
    match = game.Match("Play chess as White. Report the score on my return.")
    live = "1.e4 e5 2.Nf3 Nc6 3.Bb5 a6"
    assert match.read(two_games("White to move", live, "1-0", previous=old))[0] == "play"
    match.pending = match.moved = True
    match.tries = 2
    half = two_games("Black to move", live + " 4.Ba4", "1-0", previous="4...Nf6" if clipped else old)
    assert match.read(half)[0] == "wait"
    # The old caption can travel with its table. Both games had Ba4, so
    # seeing that same pair twice cannot establish that Black replied.
    pairs = ["1. e4 e5", "2. Nf3 Nc6", "3. Bb5 a6", "4. Ba4 Nf6"]
    board = resized_table("White to move", pairs, [0, 40, 70, 130], caption="4.Ba4 Nf6")
    assert match.displaced(board)
    assert [match.read(board)[0] for _ in range(2)] == ["wait", "unproven"]
    assert (match.ply, match.pending, match.tries) == (6, True, 2)
    assert not match.result_verified and not match.on_return


@pytest.mark.parametrize("caption,ok", [
    ("2.Nf3 Nc6 3.Bb5 a6 4.Ba4", True), ("2.Nf3 Nc6 3.Bb5 a6 4.Ba4 Nf6", True),
    ("2.Nf3 Nc6 3.Bc4 a6 4.Ba4", False), ("2.Nf3 Nc6 3.Bb5 a6 4.Bxc6", False),
    ("2.Nf3 Nc6", False), ("5.O-O Be7 6.Re1 b5", False),
])
def test_resized_table_can_scroll_past_the_start_of_a_caption(caption, ok):
    match = game.Match("Play chess as White")
    live = "1.e4 e5 2.Nf3 Nc6 3.Bb5 a6 4.Ba4 Nf6"
    assert match.read(two_games("White to move", live, "1-0"))[0] == "play"
    match.pending = match.moved = True
    match.tries = 2
    board = resized_table("White to move", ["3. Bb5 a6", "4. Ba4 Nf6", "5. O-O Be7"], [0, 40, 130], caption=caption)
    assert match.displaced(board) == (not ok)
    assert [match.read(board)[0] for _ in range(2)] == (["play", "play"] if ok else ["wait", "unproven"])
    assert (match.ply, match.pending, match.tries) == ((10, False, 0) if ok else (8, True, 2))
    assert not match.result_verified


@pytest.mark.parametrize("compact_first", [False, True])
@pytest.mark.parametrize("caption,ok", [
    ("4.Ba4 Nf6", True), ("4...Nf6", False), ("4.Bxc6 Nf6", False), ("", False), ("OCR", False),
])
def test_resized_table_needs_local_corroboration_for_a_shared_reply(compact_first, caption, ok):
    match = game.Match("Play chess as White")
    live = "1.e4 e5 2.Nf3 Nc6 3.Bb5 a6"
    assert match.read(two_games("White to move", live, "1-0", previous="4.Bxc6 Nf6"))[0] == "play"
    match.pending = match.moved = True
    match.tries = 2
    pairs = ["1. e4 e5", "2. Nf3 Nc6", "3. Bb5 a6"]
    ys = [0, 40, 70, 130]
    if compact_first:
        half = two_games("Black to move", live + " 4.Ba4", "1-0", previous="4.Bxc6 Nf6")
    else:
        half = resized_table("Black to move", pairs + ["4. Ba4"], ys)
    assert match.read(half)[0] == "wait"
    assert match.opponent and match.pending
    picture = None
    if caption == "OCR":
        picture = SimpleNamespace(lines=[("4.Ba4 Nf6", Rect(190, 150, 160, 20))])
        caption = ""
    board = resized_table("White to move", pairs + ["4. Ba4 Nf6"], ys, picture=picture, caption=caption)
    assert match.displaced(board) == (not ok)
    assert [match.read(board)[0] for _ in range(2)] == (["play", "play"] if ok else ["wait", "unproven"])
    assert (match.ply, match.pending, match.tries) == ((8, False, 0) if ok else (6, True, 2))
    assert not match.result_verified


@pytest.mark.parametrize("mode", ["old fourth", "distant fourth", "changed opening", "changed last", "OCR turn", "score", "wrong turn"])
def test_resized_table_cannot_borrow_progress_or_proof(mode):
    match = game.Match("Play chess as White. Report the score on my return.")
    live = "1.e4 e5 2.Nf3 Nc6 3.Bb5 a6"
    old = "4.Ba4 Nf6" if mode == "old fourth" else "2.Nf3 Nc6"
    assert match.read(two_games("White to move", live, "1-0", previous=old))[0] == "play"
    match.pending = match.moved = True
    match.tries = 2
    pairs = ["1. e4 e5", "2. Nf3 Nc6", "3. Bb5 a6", "4. Ba4 Nf6"]
    if mode == "changed opening":
        pairs[1] = "2. Bc4 Nc6"
    if mode == "changed last":
        pairs[2] = "3. Bb5 d6"
    status = {"OCR turn": "", "score": "1-0", "wrong turn": "Black to move"}.get(mode, "White to move")
    picture = None
    if mode == "OCR turn":
        picture = SimpleNamespace(lines=[("White to move", Rect(190, 100, 160, 20))])
    if mode.startswith("changed"):
        picture = SimpleNamespace(lines=[(live + " 4.Ba4 Nf6", Rect(190, 130, 160, 20))])
    board = resized_table(status, pairs, [0, 40, 70, 190 if mode == "distant fourth" else 130], picture=picture)
    assert match.displaced(board)
    assert [match.read(board)[0] for _ in range(2)] == ["wait", "unproven"]
    assert (match.ply, match.pending, match.tries) == (6, True, 2)
    assert not match.result_verified and not match.on_return


@pytest.mark.parametrize("mode", ["changed previous", "changed last", "stale OCR", "no turn", "other turn", "score", "partial", "gap"])
def test_shared_pair_alone_cannot_release_the_next_move(mode):
    match = game.Match("Play chess as White")
    live = "1.e4 e5 2.Nf3 Nc6 3.Bb5 a6"
    assert match.read(two_games("White to move", live, "1-0", previous="2.Nf3 Nc6"))[0] == "play"
    match.moved = match.pending = True
    pairs = ["1. e4 e5", "2. Nf3 Nc6", "3. Bb5 a6"]
    if mode == "changed previous":
        pairs[1] = "2. Bc4 d6"
    if mode == "changed last":
        pairs[2] = "3. Bb5 d6"
    if mode == "gap":
        pairs.pop()
    status = {"no turn": "", "other turn": "Black to move", "score": "1-0"}.get(mode, "White to move")
    board = resized_table(status, pairs, [120, 140, 160][:len(pairs)])
    board.partial = mode == "partial"
    if mode.startswith("changed"):
        board.line(live, game.Spot(None, Rect(190, 130, 160, 20)))
    if mode == "stale OCR":
        board.line("2.Bc4 d6 3.Bb5 a6", game.Spot(None, Rect(190, 130, 160, 20)))
    assert match.displaced(board)
    assert [match.read(board)[0] for _ in range(2)] == ["wait", "unproven"]
    assert match.ply == 6 and match.pending and not match.result_verified


@pytest.mark.parametrize("after,ok", [
    ("1.e4 e5 2.Bc4 Nc6 3.Qh5 Nf6 4.Qxf7#", True),
    ("3. Qh5 Nf6 4. Qxf7#", True),
    ("3.Qh5 d6 4.Qxf7#", False), ("3.Bb5 Nf6 4.Qxf7#", False),
    ("3.Qh5 Nf6 5.Qxf7#", False), ("4.Qxf7#", False), ("3...Nf6 4.Qxf7#", False),
    ("23.Rxd8+ Kxd8", False),
])
def test_mate_after_sidebar_closes_needs_the_live_history(after, ok):
    match = game.Match("Play chess as White until checkmate. Tell me the final score.")
    assert match.read(two_games("White to move", "1.e4 e5 2.Bc4 Nc6 3.Qh5 Nf6", "1-0"))[0] == "play"
    match.moved = match.pending = True
    screen = FakeScreen([row(40, "text", "1-0", frame=Rect(190, 100, 160, 20)),
                         row(41, "text", after, frame=Rect(190, 130, 160, 20))], app="Chess")
    end = game.Board(screen, None)
    assert match.displaced(end) == (not ok)
    assert match.read(end)[0] == "wait"
    status, report = match.read(end)
    assert status == ("done" if ok else "unproven")
    assert match.result_verified == ok and ("1-0" in report) == ok


@pytest.mark.parametrize("mode", ["fragment", "different reply", "different mate", "buttons", "partial"])
def test_vanished_sidebar_needs_one_consistent_local_score(mode):
    match = game.Match("Play chess as White. Report the score on my return.")
    assert match.read(two_games("White to move", "3.Qh5 Nf6", "1-0"))[0] == "play"
    match.moved = True
    frame = Rect(190, 130, 160, 20)
    rows = [row(1, "text", "1-0", frame=Rect(190, 100, 160, 20))]
    picture = None
    if mode == "fragment":
        rows.extend([row(2, "text", "3.Qh5 Nf6", frame=frame), row(3, "text", "4.Qxf7#", frame=frame)])
    elif mode == "buttons":
        rows.extend(row(i, "button", text, frame=frame) for i, text in enumerate(("3.", "Qh5", "Nf6"), 2))
    else:
        rows.append(row(2, "text", "3.Qh5 Nf6 4.Qxf7#", frame=frame))
        if mode != "partial":
            other = "3.Qh5 d6 4.Qxf7#" if mode == "different reply" else "3.Qh5 Nf6 4.Qxe5#"
            picture = SimpleNamespace(lines=[(other, frame)])
    s = FakeScreen(rows, app="Chess")
    s.partial = mode == "partial"
    board = game.Board(s, picture)
    assert [match.read(board)[0] for _ in range(2)] == ["wait", "unproven"]
    assert not match.result_verified and not match.on_return


def test_live_board_can_return_after_a_layout_change_and_share_a_previous_score():
    match = game.Match("Play chess as White. Tell me the final score.")
    assert match.read(two_games("White to move", "2. Nf3 Nc6", "1-0"))[0] == "play"
    match.moved = match.pending = True
    assert match.read(two_games("Black to move", "3. Bb5", "1-0"))[0] == "wait"
    displaced = FakeScreen([row(2, "text", "Previous game", frame=Rect(120, 70, 160, 20)),
                            row(3, "text", "1-0", frame=Rect(120, 100, 160, 20))], app="Chess")
    assert match.read(game.Board(displaced, None))[0] == "wait"
    assert match.read(two_games("White to move", "3. Bb5 a6", "1-0"))[0] == "play"
    assert match.ply == 6 and not match.pending
    assert [match.read(two_games("1-0", "3. Bb5 a6", "1-0"))[0] for _ in range(2)] == ["wait", "done"]


@pytest.mark.parametrize("competing", [False, True])
def test_unlabelled_history_moving_into_the_turn_area(competing):
    rows = [row(1, "text", "Your turn"), row(2, "text", "23. Rxd8+ Kxd8", frame=Rect(950, 60, 160, 20))]
    if competing:
        rows.append(row(3, "text", "3. Bb5 a6"))
    screen = FakeScreen(rows, app="Chess")
    match = game.Match("Play chess")
    assert match.read(game.Board(screen, None))[0] == "play"
    match.moved = True
    screen.rows = [row(10, "text", "1-0", frame=Rect(10, 30, 80, 24)),
                   row(11, "text", "23. Rxd8+ Kxd8", frame=Rect(10, 60, 160, 20))]
    assert match.read(game.Board(screen, None))[0] == "wait"
    assert match.read(game.Board(screen, None))[0] == ("unproven" if competing else "done")


@pytest.mark.parametrize("native,ocr,previous,ok", [
    ("2.Nf3 Nc6", "2...Nc6", False, True),
    ("1.e4 e5 2.Nf3 Nc6", "1.d4 e5 2.Nf3 Nc6", False, True),
    ("1.e4 e5 2.Nf3 Nc6", "1.e4 e5 2.Nf3 d6", False, False),
    ("2.Nf3 Nc6", "2...d6", False, False),
    ("2.Nf3 Nc6", "2.Bc4 Nc6", False, False),
    ("2.Bc4 d6", "", False, False),
    ("2.Nf3 Nc6", "", True, True),
    ("2...Nc6", "2. Nf3 Nc6", True, True),
    ("2...Nc6", "", True, False),
    ("2.Nf3", "2...Nc6", True, False),
    ("2.Bc4 Nc6", "", True, False),
])
def test_a_reply_shared_with_a_previous_game_needs_the_live_move(native, ocr, previous, ok):
    match = game.Match("Play chess")
    rows = [row(1, "text", "Your turn"), row(2, "text", "2.Nf3")]
    if previous:
        rows.extend([row(3, "text", "Previous game", frame=Rect(950, 30, 130, 20)),
                     row(4, "text", "2...Nc6", frame=Rect(950, 60, 130, 20))])
    s = FakeScreen(rows, app="Chess")
    assert match.read(game.Board(s, None))[0] == "play"
    match.moved = match.pending = True
    s.rows = s.rows[:2]
    s.swap(2, label=native)
    picture = SimpleNamespace(lines=[(ocr, Rect(11, 60, 80, 24))]) if ocr else None
    board = game.Board(s, picture)
    assert [match.read(board)[0] for _ in range(2)] == (["play", "play"] if ok else ["wait", "unproven"])
    assert (match.ply, match.pending) == ((4, False) if ok else (3, True))
    if ok:
        s.swap(2, label="2...Nc6")
        assert not match.displaced(game.Board(s, None))
        s.swap(2, label="2.Bc4 Nc6")
        assert match.displaced(game.Board(s, None))


@pytest.mark.parametrize("x,y,belongs", [(450, 50, True), (50, 50, True), (600, 50, False),
                                        (450, 85, False), (50, 85, False), (410, 50, False)])
def test_wide_status_can_replace_the_turn_from_either_edge(x, y, belongs):
    match = game.Match("Play chess")
    s = FakeScreen([row(1, "text", "Your turn", frame=Rect(450, 50, 80, 20))], app="Chess")
    assert match.read(game.Board(s, None))[0] == "play"
    match.moved = True
    s.rows.append(row(2, "text", "White won by resignation", frame=Rect(x, y, 480, 20)))
    assert match.blocked(game.Board(s, None)) == belongs  # before the turn caption clears
    s.rows = s.rows[1:]
    board = game.Board(s, None)
    assert match.blocked(board)  # losing the turn also blocks further input
    if belongs:
        assert [match.read(board)[0] for _ in range(2)] == ["wait", "done"]
    else:
        assert match.read(board)[0] == "unproven" and not match.result_verified


@pytest.mark.parametrize("native,ocr,ok", [
    ("2.g4 Qh4#", "2...Qh4#", True), ("2...Qh4#", "2.g4 Qh4#", True),
    ("2.g4 Qh4#", "2...Qh5#", False), ("2.g4 Qh4#", "2.e4 Qh4#", False),
])
def test_mate_can_be_read_as_only_the_matching_reply(native, ocr, ok):
    match = game.Match("Play chess. Explain your best move.")
    s = FakeScreen([row(1, "text", "Your turn"), row(2, "text", "Move 2")], app="Chess")
    assert match.read(game.Board(s, None))[0] == "play"
    match.moved = True
    s.swap(1, label="Black won")
    s.swap(2, label=native, frame=Rect(10, 60, 120, 20))
    board = game.Board(s, SimpleNamespace(lines=[(ocr, Rect(60, 60, 70, 20))]))
    assert match.read(board)[0] == "wait"
    status, report = match.read(board)
    assert status == "done" and ("2...Qh4#" in report) == ok


def test_grouped_history_progress_and_advice_stay_on_the_live_board():
    live = "1. e4 e5 2. Nf3 Nc6"
    s = FakeScreen([row(1, "text", "Your turn"), row(2, "text", live),
                    row(3, "text", "22. Be4 Qd8 23. Rxd8+ Kxd8", frame=Rect(990, 60, 220, 20)),
                    row(4, "text", "1. d4 d5 2. c4", secret=True)], app="Chess")
    assert game.position(s) == "Your turn. " + live
    match = game.Match("Play chess")
    assert match.read(game.Board(s, None))[0] == "play" and match.ply == 4
    match.pending = match.moved = True
    match.tries = 1
    s.swap(3, label="23. Rxd8+ Kxd8 24. Be4")
    assert match.read(game.Board(s, None))[0] == "play"
    assert (match.ply, match.tries, match.pending) == (4, 1, True)
    s.swap(2, label=live + " 3.Bb5 a6")
    assert match.read(game.Board(s, None))[0] == "play"
    assert (match.ply, match.tries, match.pending) == (6, 0, False)


@pytest.mark.parametrize("mode", ["live", "different opening", "sidebar"])
def test_grouped_mate_requires_two_matching_local_readings(mode):
    s = FakeScreen([row(1, "text", "Your turn"), row(2, "text", "1. f3 e5 2. g4")], app="Chess")
    match = game.Match("Play chess. Explain your best move.")
    assert match.read(game.Board(s, None))[0] == "play"
    match.moved = True
    s.swap(2, label="1. f3 e5 2. g4 Qh4#")
    if mode == "sidebar":
        s.swap(2, frame=Rect(980, 60, 220, 20))
    else:
        assert "1. f3 e5 2. g4 Qh4#" in game.position(s)
    s.swap(1, label="Black won by checkmate")
    assert match.read(game.Board(s, None))[0] == "wait"
    if mode == "different opening":
        s.swap(2, label="1. f4 e5 2. g4 Qh4#")
    status, report = match.read(game.Board(s, None))
    assert status == "done"
    assert ("2...Qh4#" in report) == (mode == "live")


@pytest.mark.parametrize("text", [
    "1. f3 e5 3. g4 Qh4#", "1. f3 2. g4 Qh4#", "1. f3 e5 2... Qh4#",
    "1. f3 e5 1. g4 Qh4#", "1... f3 e5 2. g4 Qh4#", "1. f3# e5 2. g4",
    "1. f3 e5 2. g4 Qh4#…", "1. f3 e5 2.", "1. f3 e5 2. g4 Qh4# private message",
    "1. e4 e5 2. e2e4", "analysis 1. e4 e5 2. Nf3", "1. e4 e5 2. Nf3\nprivate",
])
def test_grouped_history_never_uses_a_partial_or_untrusted_line(text):
    s = FakeScreen([row(1, "text", "Your turn"), row(2, "text", text)], app="Chess")
    board = game.Board(s, None)
    assert not board.history and not board.mates and not game.position(s)
