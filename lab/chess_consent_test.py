"""Chess consent through TerpPilot.run, using only a scripted planner and a made-up page."""
import unittest
from unittest.mock import Mock, patch

from horizon_test import Stage, planner, pilot


PLAY = "Play a full game of chess."
HOLD = PLAY + " Ask before every move."
ADVICE = PLAY + " Show me the best chess move, but ask before playing it."
ANSWER = dict(do="answer", say="g1f3")


class ChessConsent(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(pilot.pc, "covers", return_value=False))
        self.enterContext(patch.object(pilot.gaming, "closed", return_value=None))

    def board(self, history=True, reply=None):
        w = Stage(True)
        w.title = "Practice chess"
        last = len(w.rows)
        w.rows[last]["label"] = "Your turn"
        if history:
            w.rows[last + 1] = dict(w.rows[last], id=last + 1, label="1.e4 e5",
                                    at=(0, 40 * last + 40, 200, 40 * last + 70))

        def click(row):
            w.did.append(row["label"])
            w.rows[last]["label"] = "Selected square g1" if len(w.did) == 1 else "Opponent's turn"

        def plan(_):
            if reply is not None and len(p.brain.prompts) == 1:
                return reply
            if len(w.did) < 2:
                square = ("g1", "f3")[len(w.did)]
                return [dict(do="click", id=w.buttons.index(square) + 1), dict(do="look")]
            return [dict(do="done", expect=[dict(shows="Opponent's turn")])]

        w.click = click
        p, desk = planner(w, plan)
        p.services["pc"] = lambda step, page: w.did.append("pc " + step["act"])
        p.approve = Mock(return_value=True)
        return w, p, desk

    def test_permission_precedes_shortcuts_and_planning(self):
        for goal in (HOLD, "Ask each turn.", "Only move when I say so.", "Click Square g1, but ask me before moving.",
                     "Don't move without asking.", "Ask me first.", "Wait for my approval.", "Only move with my permission.",
                     "Ask before moving g1 to f3.", "Play chess without asking, but ask me first."):
            with self.subTest(goal=goal):
                w, p, desk = self.board()
                self.assertIsNone(p.run(goal, w, pilot.LOCAL_TURNS, desk, quick=True))
                result = p.run(goal, w, pilot.LOCAL_TURNS, desk)
                self.assertEqual((result["status"], w.did, p.brain.prompts), ("ask", [], []))
                p.approve.assert_not_called()

    def test_only_a_direct_waiver_skips_the_pause(self):
        w, _, _ = self.board()
        for goal in ("Play chess without asking me for permission.", "Play chess. Don't ask before every move.",
                     "Play a full game of chess without my approval."):
            self.assertFalse(pilot.horizon.requires_approval(goal, w), goal)
        for goal in ("Don't play chess without my approval.", "Play chess without asking, but wait for my approval.",
                     "Play chess for me. Ask me first.", "Play chess on this site, but ask me first."):
            self.assertTrue(pilot.horizon.requires_approval(goal, w), goal)
        for goal in ("Ask me before you move the file.", "Move the folder when I say so.", "Ask before moving Chess.pdf.",
                     "Play the song, but ask me first.", "Ask before playing that song.", "Ask me first before playing the chess soundtrack."):
            self.assertFalse(pilot.horizon.requires_approval(goal, w), goal)

    def test_preview_precedes_play_and_excludes_private_text(self):
        w, p, desk = self.board(reply=[ANSWER])
        last = len(w.rows)
        w.rows[last + 1] = dict(w.rows[last], id=last + 1, label="private-777", is_password=True)
        result = p.run("Show me a move before you play it.", w, pilot.LOCAL_TURNS, desk)
        self.assertEqual((result["status"], w.did, len(p.brain.prompts)), ("ask", [], 1))
        self.assertIn("1.e4 e5", p.brain.prompts[0])
        self.assertNotIn("private-777", p.brain.prompts[0])
        self.assertIn("g1", result["say"].lower())
        self.assertIn("f3", result["say"].lower())
        p.approve.assert_not_called()

    def test_final_words_supersede_the_pending_plans(self):
        for source in ("head", "second", "late"):
            with self.subTest(source=source):
                w, p, desk = self.board()
                amended = Mock(side_effect=[(HOLD, True)] if source == "head" else [HOLD, None])
                result = p.run(PLAY, w, pilot.LOCAL_TURNS, desk, **{source: amended})
                amended.assert_called()
                self.assertEqual((result["status"], w.did), ("ask", []))
                self.assertLessEqual(len(p.brain.prompts), 1)
                p.approve.assert_not_called()

    def test_final_words_precede_a_matching_square_shortcut(self):
        goal = "Click Square f3"
        for source in (None, "second", "late"):
            with self.subTest(source=source):
                w, p, desk = self.board()
                w.rows[w.buttons.index("g1") + 1]["selected"] = True
                p.aim = lambda row, page: page.point(row)
                w.press = Mock(side_effect=lambda row: w.click(row) or True)
                amended = Mock(side_effect=[goal + ", but ask me before moving.", None])
                result = p.run(goal, w, pilot.LOCAL_TURNS, desk, **({source: amended} if source else {}))
                if source:
                    self.assertEqual((result["status"], w.did), ("ask", []))
                    amended.assert_called()
                    w.press.assert_not_called()
                else:
                    self.assertEqual((result["status"], w.did, p.brain.prompts), ("done", ["Square f3"], []))
                    w.press.assert_called_once()
                p.approve.assert_not_called()

    def test_permission_added_after_one_click_stops_the_rest(self):
        w, p, desk = self.board()
        more = [HOLD]
        def late():
            return more.pop() if more and w.did else "" if more else None
        result = p.run(PLAY, w, pilot.LOCAL_TURNS, desk, late=late)
        self.assertFalse(more)
        self.assertEqual((result["status"], w.did, len(p.brain.prompts)), ("ask", ["Square g1"], 1))
        p.approve.assert_not_called()

    def test_no_history_no_guess(self):
        w, p, desk = self.board(history=False, reply=[ANSWER])
        result = p.run(ADVICE, w, pilot.LOCAL_TURNS, desk)
        self.assertEqual((result["status"], w.did, p.brain.prompts), ("ask", [], []))

    def test_advice_rejects_actions_and_extra_output(self):
        for reply in ([dict(do="click", id=1)], [ANSWER, dict(do="pc", act="play")],
                      [ANSWER, ANSWER], [dict(do="answer", say="g1f3 now")], [dict(ANSWER, act="play")],
                      'Try this: {"do":"answer","say":"g1f3"}\n', '{"do":"click","do":"answer","say":"g1f3"}\n'):
            with self.subTest(reply=reply):
                w, p, desk = self.board(reply=reply)
                result = p.run(ADVICE, w, pilot.LOCAL_TURNS, desk)
                self.assertEqual((result["status"], w.did, len(p.brain.prompts)), ("ask", [], 1))
                self.assertNotIn("g1", result["say"].lower())
                p.approve.assert_not_called()

    def test_no_advice_after_stop_or_a_changed_board(self):
        for change in ("stop", "history", "turn", "route"):
            with self.subTest(change=change):
                w, p, desk = self.board()
                def changed(_):
                    if change == "stop": p.halted = True
                    if change == "history": w.rows[len(w.rows)]["label"] = "1.d4 d5"
                    if change == "turn": w.rows[len(w.rows) - 1]["label"] = "Opponent's turn"
                    if change == "route": w.url += "/another"
                    return [ANSWER]
                p.brain.plan = changed
                result = p.run(ADVICE, w, pilot.LOCAL_TURNS, desk)
                self.assertEqual((w.did, len(p.brain.prompts)), ([], 1))
                self.assertIn(result["status"], ("ask", "stopped"))
                if change == "stop": self.assertEqual(result["status"], "stopped")
                self.assertNotIn("g1", result["say"].lower())
                p.approve.assert_not_called()

    def advised(self):
        w, p, desk = self.board(reply=[ANSWER])
        self.assertIsNone(p.run(ADVICE, w, pilot.LOCAL_TURNS, desk, quick=True))
        self.assertFalse(p.brain.prompts)
        result = p.run(ADVICE, w, pilot.LOCAL_TURNS, desk)
        self.assertEqual((result["status"], w.did, len(p.brain.prompts)), ("ask", [], 1))
        for square in ("g1", "f3"):
            self.assertIn(square, result["say"].lower())
        return w, p, desk

    def test_advice_only_and_a_follow_up_asking_why_never_play(self):
        with self.subTest("explicitly no play"):
            w, p, desk = self.board(reply=[ANSWER])
            result = p.run("Show me the best chess move, but don't play it.", w, pilot.LOCAL_TURNS, desk)
            self.assertEqual((result["status"], w.did, len(p.brain.prompts)), ("ask", [], 1))
            for square in ("g1", "f3"):
                self.assertIn(square, result["say"].lower())
            p.approve.assert_not_called()
        with self.subTest("unnamed move"):
            w, p, desk = self.advised()
            result = p.run("Play it and tell me why.", w, pilot.LOCAL_TURNS, desk)
            self.assertEqual((result["status"], w.did, len(p.brain.prompts)), ("ask", [], 1))
            p.approve.assert_not_called()

    def test_ambiguous_follow_ups_run_neither_a_move_nor_media(self):
        w, p, desk = self.advised()
        # On this simulated page, even "play it" could start the player.
        w.url = "https://www.youtube.com/watch?v=fixture"
        for reply in ("Yes please", "Play it", "Please play it now", "Play the move", "Go ahead",
                      "Please do", "Go for it", "Make the suggested move"):
            with self.subTest(reply=reply):
                self.assertIsNone(p.run(reply, w, pilot.LOCAL_TURNS, desk, quick=True))
                result = p.run(reply, w, pilot.LOCAL_TURNS, desk)
                self.assertEqual((result["status"], w.did, len(p.brain.prompts)), ("ask", [], 1))
                p.approve.assert_not_called()

    def test_explicit_moves_and_songs_remain_possible(self):
        w, p, desk = self.advised()
        result = p.run("Play g1f3", w, pilot.LOCAL_TURNS, desk)
        self.assertEqual((result["status"], w.did), ("done", ["Square g1", "Square f3"]))
        w, p, desk = self.advised()
        w.url = "https://www.youtube.com/watch?v=fixture"
        result = p.run("Play the song", w, pilot.LOCAL_TURNS, desk)
        self.assertEqual((result["status"], w.did, len(p.brain.prompts)), ("done", ["pc play"], 1))


if __name__ == "__main__":
    unittest.main(verbosity=2)
