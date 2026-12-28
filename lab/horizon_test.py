"""A local request can cross many turns. No real app, speaker, model, network or account."""
from here import LAB, ROOT, SCRATCH
import datetime
import json
import queue
import sys
import threading
import time
import unittest
from types import SimpleNamespace as Fake
from unittest.mock import Mock, patch

sys.path[:0] = [ROOT, LAB]
import app, begun, horizon, injection_test as rig, pilot, steps
from horizon_script import GAME, PLAY, Script

WORK = "Finish rendering all the layers"
SESSIONS = "Manage my sessions while I am away"
MONITOR = "Watch this window until I tell you to stop"


class PageClock:
    # Stage changes synchronously on every click. Skip only the planner's
    # fixed pause for a page to update, keeping the real clock for limits.
    def __getattr__(self, name):
        return getattr(time, name)

    def sleep(self, seconds):
        if seconds != .06:
            time.sleep(seconds)


class Stage(rig.Page):
    def __init__(self, game=False):
        self.buttons = sorted(set(PLAY)) if game else ["Adjust"]
        self.game = game
        super().__init__(*[dict(label=("Square " if game else "") + x) for x in self.buttons],
                         dict(label="Ready", role="Text"), title="Practice", url="https://practice.invalid/board")

    def mark(self, text):
        self.rows[len(self.rows)]["label"] = self.words = text

    def click(self, row):
        self.did.append(row["label"])
        n = len(self.did)
        if self.game:
            self.mark("White won by checkmate" if n == len(PLAY) else "Move " + " ".join(PLAY[:n]))
        else:
            self.mark(f"Rendered layer {n}")


def planner(window, plan):
    brain = Script(plan)
    p = pilot.TerpPilot(rig.Driver(window), brain, lambda *a, **k: False)
    d = Fake(describe=lambda w: "", current=lambda: window, known=lambda n: window, windows=list, rolling=lambda: False)
    return p, d


def play(w):
    n = len(w.did)
    if n == len(PLAY):
        return [dict(do="done", say="White won.", expect=[dict(shows="White won by checkmate")])]
    return [dict(do="click", id=w.buttons.index(PLAY[n]) + 1), dict(do="look")]


class CanvasFrames(unittest.TestCase):
    def play(self, case):
        import base64
        import cv2
        import numpy as np
        import sight

        class Tiles(rig.Page):
            see, look, bare = pilot.Window.see, pilot.Window.look, pilot.Window.bare
            canvas = (0, 0, 720, 720)
            def covers(self): return []
            def stir(self):
                if case == "highlight":
                    image[248:472, 248:472] = 200
                if case == "revoke":
                    self.eyes = None
                if case == "switch":
                    self.url += "/new"
                if case == "move":
                    self.canvas = (1, 0, 720, 720)
                if case == "cancel":
                    p.halted = True
                if case == "expired":
                    p.brain.cut = 1
            def tap(self, x, y):
                self.did.append((x, y))
                if case != "twice":
                    image[248:472, 248:472] = 200

        # The tiles have no lettering, icons or accessible controls.
        w = Tiles(title="Tiles", url="https://practice.invalid/tiles")
        image = np.full((720, 720, 3), 235, np.uint8)
        for y in range(8, 720, 240):
            for x in range(8, 720, 240):
                image[y:y+224, x:x+224] = (190, 100, 55)
        image[248:472, 248:472] = (20, 30, 180)
        original = image.copy()
        pictures = []

        class Player(Script):
            sees = case != "no vision"
            def ask(self, text, on_text=None, picture=None):
                pictures.append(picture)
                return super().ask(text, on_text, picture)

        def plan(prompt):
            if len(pictures) > 1:
                return [dict(do="ask", say="Which tile?")]
            if case == "changed":
                image[248:472, 248:472] = 200
            at = {"outside": [720, 360], "boolean": [True, 360], "string": ["360", 360]}.get(case, [360, 360])
            point = dict(do="point", target="red tile", at=at)
            if case == "unseen":
                p.pictured = None  # drawing the PNG alone is not proof of delivery
            if case == "id":
                point["id"] = 12
            return [point] * (2 if case == "twice" else 1) + [dict(do="done")]

        def capture(window):
            return image.copy(), (0, 0), 1, 1

        questions = []

        def approve(what, chosen):
            questions.append(what)
            if case in ("changed during approval", "changed back"):
                image[10, 10] = 0
                if case == "changed back":
                    w.look()
                    image[:] = original
            if case == "lost during approval":
                shot.side_effect = OSError("capture unavailable")
                try:
                    w.look()
                except pilot.Stop:
                    pass
                shot.side_effect = capture
            return case != "declined"

        p = pilot.TerpPilot(rig.Driver(w), Player(plan), approve)
        approval = case in ("approved", "declined", "changed during approval", "changed back", "lost during approval")
        if approval:
            p.risk = lambda step, window: "Clear the red tile?" if step["do"] == "point" else None
        with patch.object(sight.Sight, "windows", {}), patch.object(sight, "capture", side_effect=capture) as shot, \
                patch.object(sight, "lines_in", return_value=[]), patch.object(sight.tk, "boxes", return_value=[]):
            if case in ("failed", "no opt-in", "no vision"):
                # Even a previously sent picture of this exact tile is no authority.
                w.look().sight.drawn(w.painted)
                if case == "failed":
                    shot.side_effect = OSError("no current frame")
                elif case == "no opt-in":
                    w.eyes = None
            result = p.run("Click the red tile", w, pilot.LOCAL_TURNS)
        self.assertFalse(w.rows or w.painted)
        if approval:
            self.assertEqual(questions, ["Clear the red tile?"])
        if case in ("failed", "no opt-in", "no vision"):
            self.assertFalse(any(pictures))
        else:
            self.assertTrue(pictures[0], result["say"])
            shown = cv2.imdecode(np.frombuffer(base64.b64decode(pictures[0]), np.uint8), 1)
            self.assertTrue(np.array_equal(shown, original))
        return w.did, result

    def test_bare_tile_reaches_the_planner_and_responds_to_one_verified_point(self):
        taps, result = self.play("current")
        self.assertEqual(taps, [(360, 360)], result["say"])
        self.assertEqual(result["status"], "done", result["say"])

    def test_approval_must_still_match_the_same_visible_canvas(self):
        for case in ("approved", "declined", "changed during approval", "changed back", "lost during approval"):
            with self.subTest(case=case):
                taps, result = self.play(case)
                self.assertEqual(taps, [(360, 360)] if case == "approved" else [], result)
                self.assertEqual(result["status"] == "done", case == "approved", result)

    def test_a_bare_frame_permits_only_one_coordinate(self):
        taps, result = self.play("twice")
        self.assertEqual(taps, [(360, 360)], result["say"])
        self.assertNotEqual(result["status"], "done")

    def test_no_point_from_stale_unavailable_or_unseen_pixels(self):
        for case in ("failed", "no opt-in", "no vision", "changed", "outside", "unseen", "id",
                     "boolean", "string", "highlight", "revoke", "switch", "move", "cancel", "expired"):
            with self.subTest(case=case):
                taps, result = self.play(case)
                self.assertFalse(taps)
                self.assertNotEqual(result["status"], "done")


class BoundedTimers(unittest.TestCase):
    def test_declining_local_interval_does_not_let_the_planner_set_it_forever(self):
        text = "Remind me every five minutes for an hour to go."
        for fields in (dict(every=5), dict(every=5, count=12), dict(every=5, until="15:00")):
            with self.subTest(fields=fields):
                w, dispatched = Stage(), []
                def plan(prompt):
                    if len(p.brain.prompts) == 1:
                        return [{"do": "timer", "for": "to go", **fields}, dict(do="done", say="Done.")]
                    if len(p.brain.prompts) == 2:
                        return [{"do": "timer", "for": "to go", "minutes": n} for n in range(5, 61, 5)] + [dict(do="done", say="Done.")]
                    return [dict(do="ask", say="Which time?")]
                p, d = planner(w, plan)
                p.services["timer"] = lambda step, page: dispatched.append(step.copy())
                result = p.run(text, w, pilot.LOCAL_TURNS, d)
                self.assertEqual([s.get("minutes") for s in dispatched], list(range(5, 61, 5)), result)
                self.assertFalse(any(s.get("every") or s.get("days") for s in dispatched))
                self.assertEqual(result["status"], "done", result)


class NoteSources(unittest.TestCase):
    request = "Use my Obsidian notes to answer this"

    def rig(self, kind):
        from across import Across
        w = Stage()
        p, d = planner(w, lambda _: [dict(do="ask", say="What else?")])
        h = p.host = Fake(desktop=d, terppilot=p, owner=lambda do: None)
        h.across = Across(h)
        d.shy = lambda hwnd: kind == "private"
        if kind in ("active", "replaced"):
            w.app, w.url = "obsidian.exe", ""
        vault = dict(window_id=w.at["window_id"], pid=w.at["pid"], app_name="Obsidian.exe", title="Private vault")
        calls = []
        def windows(age=2):
            calls.append(age)
            if kind == "gone":
                raise OSError("cannot enumerate")
            if kind == "missing":
                return [dict(vault, app_name="Notepad.exe", title="Obsidian Notes")]
            if kind == "ambiguous":
                return [dict(vault, window_id=n) for n in (21, 22)]
            if kind == "changed" and len(calls) > 1 or kind == "replaced" and len(calls) > 2:
                return [dict(vault, pid=88)]
            return [vault]
        d.windows, d.at = windows, Mock(side_effect=AssertionError("wrong window"))
        return w, p, d, calls

    def test_named_source_or_clarification_before_planning(self):
        import across
        for kind in ("missing", "ambiguous", "private", "gone", "changed", "different app", "replaced"):
            with self.subTest(kind=kind):
                w, p, d, _ = self.rig(kind)
                got = p.run(self.request, w, pilot.LOCAL_TURNS, d)
                self.assertEqual((got["status"], got["say"], got["steps"]), ("ask", across.NOTE_QUESTION, []))
                self.assertEqual(p.brain.prompts, [])
                self.assertFalse(w.did or p.chess_question)
                d.at.assert_not_called()

    @staticmethod
    def hour(h):
        """The clock that reminders are read against. The test must say the same at any time of day."""
        return patch("when.time", Fake(time=lambda: datetime.datetime(2026, 12, 21, h, 30).timestamp()))

    def test_reminder_label_does_not_read_notes(self):
        for text in ("Remind me tomorrow at nine to check my notes in OneNote", "Remind me in ten minutes to check my Obsidian notes"):
            for kind in ("missing", "active"):
                w, p, d, reads = self.rig(kind)
                p.host.quick = lambda *a: None
                p.services["timer"] = Mock(return_value="Okay")
                with self.hour(12):
                    got = p.run(text, w, pilot.LOCAL_TURNS, d)
                self.assertEqual(got["status"], "done", got)
                p.services["timer"].assert_called_once()
                self.assertTrue(text.endswith(p.services["timer"].call_args.args[0]["for"]))
                self.assertFalse(reads or p.brain.prompts)

    def test_reminder_whose_time_is_open_does_not_ask_for_a_note(self):
        import across
        # Just after midnight "tomorrow" may be today, so the planner has to ask. It used to be asked which note to read.
        w, p, d, _ = self.rig("missing")
        p.host.quick = lambda *a: None
        with self.hour(2):
            got = p.run("Remind me tomorrow at nine to check my notes in OneNote", w, pilot.LOCAL_TURNS, d)
        self.assertEqual((got["status"], got["say"]), ("ask", "What else?"))
        for h in (2, 12):
            with self.hour(h):
                for text in ("Remind me to check my OneNote notes", "Please remind me tomorrow at nine to read my notes in Obsidian", "Set a reminder for tomorrow at three to use my Obsidian notes",
                             "Can you remind me on Friday to add milk to my OneNote notes?", "Remind me later today to compare my Obsidian notes with the plan"):
                    self.assertEqual(across.note_apps(text), (), (h, text))
                for text in ("Remind me what to buy, use my OneNote notes", "Remind me what my OneNote notes say, read them", "Remind me in short what to do from my Obsidian notes, read them",
                             "Read my OneNote notes and remind me to call whoever is in there", "Use my Obsidian notes to answer this", "Remind me to call Mum. Read my OneNote notes.",
                             "Remind me how to use my Obsidian notes, read them", "Remind me, from my OneNote notes, who to call. Look up the name."):
                    self.assertTrue(across.note_apps(text), (h, text))

    def test_quoted_prompt_is_not_a_note_source(self):
        import across
        for text in ('Write Codex a proper prompt that says "Remind me tomorrow at nine to check my Obsidian notes". Make it short.',
                     'Write Codex a proper prompt that says "Remind me tomorrow at nine to check my Obsidian notes".',
                     'Write Codex a proper prompt that says “Check my Obsidian notes”.',
                     "Write a proper prompt for Codex: 'Check my Obsidian notes'"):
            with self.subTest(text=text):
                self.assertEqual(across.note_apps(text), ())
                self.assertFalse(across.note_reminder(text))
                w, p, d, _ = self.rig("missing")
                p.host.quick = lambda *a: None
                got = p.run(text, w, pilot.LOCAL_TURNS, d)
                self.assertEqual(got["say"], "What else?")
                self.assertIn("Obsidian", str(p.brain.prompts))
        self.assertEqual(across.note_apps('Use my OneNote notes to write Codex a proper prompt saying "check my Obsidian notes".'), ("onenote.exe",))
        self.assertEqual(across.note_apps('Read my Obsidian notes on "proper prompt".'), ("obsidian.exe",))

    def test_quoted_thread_message_does_not_look_for_notes_or_set_a_timer(self):
        import across
        for text in ('Send the Orchard Bell thread exactly "Check my Obsidian notes for the kite sketches".',
                     'Tell the Copper Kites thread exactly “Remind me tomorrow at nine to check my Obsidian notes”.',
                     "Message the Orchard Bell thread 'Check my notes'.",
                     'Send "Check my notes" to the Orchard Bell thread.',
                     'Write Codex a proper prompt saying "Check my notes".'):
            with self.subTest(text=text), self.hour(12):
                w, p, d, reads = self.rig("missing")
                p.host.quick = lambda *a: None
                p.services["timer"] = Mock(return_value="Okay")
                got = p.run(text, w, pilot.LOCAL_TURNS, d)
                self.assertEqual((got["status"], got["say"]), ("ask", "What else?"))
                self.assertIn(json.dumps(text, ensure_ascii=False), p.brain.prompts[0])
                self.assertFalse(reads or w.did or across.note_reminder(text))
                p.services["timer"].assert_not_called()
                d.at.assert_not_called()

    def test_real_source_outside_a_thread_message_still_required(self):
        import across
        message = 'Send the Orchard Bell thread exactly "Check my Obsidian notes".'
        for text in ("Use my OneNote notes. " + message, message + " Read my OneNote notes.",
                     message + " Use my OneNote notes and attach the summary."):
            with self.subTest(text=text):
                self.assertEqual(across.note_apps(text), ("onenote.exe",))
                w, p, d, _ = self.rig("missing")
                got = p.run(text, w, pilot.LOCAL_TURNS, d)
                self.assertEqual((got["status"], got["say"]), ("ask", across.NOTE_QUESTION))
                self.assertFalse(p.brain.prompts or w.did)
        self.assertEqual(across.omitted_notes(message + " Do not read my OneNote notes."), {"onenote.exe"})

    def test_note_request_after_a_reminder_still_needs_its_source(self):
        import across
        w, p, d, _ = self.rig("missing")
        got = p.run("Remind me in ten minutes to call Mum. Read my Obsidian notes.", w, pilot.LOCAL_TURNS, d)
        self.assertEqual((got["status"], got["say"]), ("ask", across.NOTE_QUESTION))
        self.assertFalse(p.brain.prompts)

    def test_open_note_is_not_needed_to_clarify_a_reminder_time(self):
        for label in ("Remind me tomorrow at nine to check my notes in Obsidian",
                      "Remind me just to check my OneNote notes"):
            w, p, d, reads = self.rig("active")
            p.host.quick = lambda *args: None
            with self.hour(2), patch.object(w, "read", wraps=w.read) as read:
                result = p.run(label, w, pilot.LOCAL_TURNS, d)
            self.assertEqual(result["status"], "ask", result)
            self.assertFalse(reads)
            read.assert_not_called()

    def test_short_note_prefix_waits_for_the_named_app(self):
        import across
        for prefix in ("Use my notes", self.request):
            w, p, d, reads = self.rig("missing")
            def final(known):
                self.assertFalse(reads or w.did)
                return self.request, True
            got = p.run(prefix, w, pilot.LOCAL_TURNS, d, head=final)
            self.assertEqual((got["status"], got["say"]), ("ask", across.NOTE_QUESTION))
            self.assertFalse(w.did or p.brain.prompts)
            d.at.assert_not_called()

    def test_early_voice_note_waits_for_the_final_request(self):
        import across
        w, p, d, reads = self.rig("missing")
        s = session(w, lambda text: self.fail("unexpected planner call"))
        s.terppilot, s.desktop = p, d
        p.run = Mock(wraps=p.run)
        d.current = Mock(return_value=w)
        s.tried_it = Mock()
        result = threading.Event()
        def pushed(**item):
            s.pushed.append(item)
            if item.get("status"):
                result.set()
        s.push = pushed
        try:
            s.jobs.put((s.epoch, "Use my notes", [], -1))
            s.jobs.put((s.epoch, self.request, [], None))
            # A queued shutdown would be mistaken for an answer to the question.
            self.assertTrue(result.wait(3), (s.failures, s.pushed))
        finally:
            s.jobs.put(None)
            s.worker.join(5)
        self.assertFalse(s.worker.is_alive())
        self.assertEqual(s.failures, [])
        s.tried_it.assert_called_once_with("Use my notes", -1, None)
        d.current.assert_called_once()
        p.run.assert_called_once()
        self.assertEqual(p.run.call_args.args[0], self.request)
        self.assertEqual(reads, [0])
        self.assertFalse(w.did or p.brain.prompts)
        self.assertTrue(any(x.get("status") == "ask" and x.get("text") == across.NOTE_QUESTION for x in s.pushed), s.pushed)

    def test_corrected_note_app_is_checked_before_answering(self):
        import across
        for which in ("late", "second"):
            w, p, d, _ = self.rig("missing")
            got = p.run("Use my notes to answer this", w, pilot.LOCAL_TURNS, d,
                        **{which: Mock(side_effect=[self.request, None])})
            self.assertEqual((got["status"], got["say"]), ("ask", across.NOTE_QUESTION))
            self.assertFalse(w.did or p.brain.prompts)
            d.at.assert_not_called()

    def test_matching_foreground_and_ordinary_questions_still_plan(self):
        for text in (self.request, "What is this?"):
            w, p, d, reads = self.rig("active")
            got = p.run(text, w, pilot.LOCAL_TURNS, d)
            self.assertEqual((got["status"], got["say"]), ("ask", "What else?"), got)
            self.assertEqual(len(p.brain.prompts), 1)
            self.assertEqual(reads, [0, 0, 0] if text == self.request else [])
            d.at.assert_not_called()


class Turns(unittest.TestCase):
    def test_chess_readings_must_agree_on_each_shared_move(self):
        def board(*lines, previous=False):
            rows = [dict(role="Text", label=line, at=(120, y, 280, y + 20))
                    for y, line in enumerate(("Your turn", *lines), 80)]
            if previous:
                rows += [dict(role="Text", label=line, at=(920, y, 1090, y + 20))
                         for y, line in enumerate(("Previous game", "2... Nc6", "0-1"), 80)]
            return rig.Page(*rows, title="Chess", url="https://practice.invalid/board/4")

        for readings, ok in ((("2. Nf3 Nc6", "2... Nc6"), True), (("2... Nc6", "2. Nf3 Nc6"), True),
                             (("2. Nf3 Nc6", "2... d6"), False), (("2. Bc4 Nc6", "2... Nc6"), False)):
            with self.subTest(readings=readings):
                game = horizon.Match(board("2. Nf3"))
                now = board(*readings)
                self.assertEqual(game.advance(now, True, True), ok)
                self.assertEqual(game.verified, ok)
                self.assertEqual(game.ply, 4 if ok else 3)
                if ok:
                    self.assertFalse(game.displaced(now))
                    self.assertTrue(game.displaced(board("2. Bc4 Nc6")))

        for moves, good in (("2. Nf3 Nc6", True), ("2... Nc6", False), ("2. Bc4 Nc6", False)):
            with self.subTest(moves=moves):
                game = horizon.Match(board("2. Nf3", previous=True))
                now = board(moves)
                self.assertEqual(game.advance(now, True, True), good)
                self.assertEqual(game.ply, 4 if good else 3)
                if good:
                    self.assertFalse(game.displaced(now))
                    self.assertFalse(game.displaced(board("2... Nc6")))
                    self.assertTrue(game.advance(board("3. Bb5"), True, True))

    def test_incomplete_session_status_cannot_authorize_management(self):
        for partial in (True, False):
            with self.subTest(partial=partial):
                actions = []
                def serve(step, window):
                    actions.append(step["act"])
                    if step["act"] == "status":
                        step.observe([dict(app="t3", ok=True, partial=partial, rows=[
                            dict(id="81", state="needs_you", _request=(17,))])])
                        return "I could only check some sessions" if partial else "One waiting for you."
                    return "Accepted"
                part = Fake(DO={"agent"}, serve=serve)
                steps = iter([dict(do="agent", act="status"), dict(do="agent", act="send", to="Job 81", text="Continue")])
                def plan(text):
                    step = next(steps, None)
                    return [step, dict(do="look")] if step else "look wait\n"
                w = Stage()
                p, desktop = planner(w, plan)
                p.host = Fake(addons={"agents": part}, owner=lambda do: part if do == "agent" else None)
                result = p.run(SESSIONS, None, pilot.LOCAL_TURNS, desktop)
                self.assertEqual(result["status"], "waiting", result)
                self.assertEqual(actions, ["status"] if partial else ["status", "send"])
                self.assertEqual(p.session_action, not partial)
                self.assertFalse(w.did)

    def test_session_changes_during_a_returning_planner_pass(self):
        from unittest.mock import Mock
        def rows(a, b):
            return [dict(app=name, ok=bool(state), why="timeout" if not state else "",
                         rows=[dict(id=name, state=state, updated=1)] if state else [])
                    for name, state in (("claude", a), ("codex", b))]

        def poll(s, states):
            part.known, part.fresh = rows(*states), time.time()
            s.jobs = Fake(get=Mock(side_effect=[queue.Empty, None]), empty=lambda: True)
            result = s.standing.next_job(s)
            self.assertFalse(s.standing.error)
            return result is not None

        working = ("done", "working", "One working. One finished.")
        waiting = ("done", "needs_you", "One waiting for you in Codex.")
        offline = ("done", None, "One finished. I could not reach Codex.")
        for case, replies, final, wake in [
                ("Codex started and finished during the pass", [working], ("done", "done"), True),
                ("the planner already saw the question", [waiting], ("done", "needs_you"), False),
                ("a partial read keeps the last successful answer", [waiting, offline], ("done", "needs_you"), False),
                ("the question came after the read", [working], ("done", "needs_you"), True),
                ("identical summary ended the pass before delivery",
                 [working, ("working", "done", working[2])], ("working", "done"), True)]:
            with self.subTest(case=case):
                part = Fake(known=rows("working", "done"), fresh=time.time(), DO={"agent"})
                actions, reply = [], replies == [waiting]
                def serve(step, window):
                    actions.append(step["act"])
                    if step["act"] == "send":
                        return "Codex accepted it."
                    a, b, text = replies[len(actions) - 1]
                    step.observe(rows(a, b))
                    return text
                part.serve = serve
                def plan(text):
                    if len(actions) < len(replies):
                        return [dict(do="agent", act="status"), dict(do="look")]
                    if reply and actions == ["status"]:
                        return [dict(do="agent", act="send", to="Codex", text="Continue"), dict(do="look")]
                    return "look wait\n"
                w = Stage()
                p, desktop = planner(w, plan)
                p.host = Fake(addons={"agents": part}, owner=lambda do: part if do == "agent" else None)
                s = Fake(host=p.host, terppilot=p, epoch=1, pending=False, dictation=Fake(on=False), push=lambda **kw: None)
                s.standing = horizon.Watch(1, SESSIONS, "sessions", s)
                self.assertTrue(poll(s, ("done", "done")))  # Claude finishes and wakes the watch.
                result = p.run(SESSIONS, None, pilot.LOCAL_TURNS, desktop, returning=s.standing)
                self.assertEqual(result["status"], "waiting", result)
                self.assertEqual(actions, ["status"] * len(replies) + (["send"] if reply else []))
                self.assertEqual(len(p.brain.prompts), len(set(r[2] for r in replies)) + 1 + int(reply))
                s.standing = horizon.Watch(1, SESSIONS, "sessions", s, s.standing)
                if replies[-1] == offline:
                    self.assertNotIn("codex", s.standing.live)
                    self.assertIn("reconnect", s.standing.line)
                self.assertEqual(poll(s, final), wake)
                self.assertFalse(poll(s, final))
                self.assertFalse(w.did)

    def test_only_a_new_matching_field_can_count_past_the_clock_mask(self):
        w = rig.Native(dict(role="Edit", label="Start", value="09:00"), title="Schedule", app="practice.exe", url="")
        progress = horizon.Progress(w)
        step = dict(do="set", id=1, value="10:01")
        before = progress.before(w, step, "Set Start", "")
        actions = [(step, before)]
        self.assertFalse(progress.checked_clock(w, actions))    # ignored
        w.rows[1]["value"] = "10:02"
        self.assertFalse(progress.update(w, False, [], 0))
        self.assertFalse(progress.checked_clock(w, actions))    # a clock that moved on its own
        w.rows[1]["value"] = "10:01"
        for key, changed in (("is_password", True), ("enabled", False), ("role", "Text"), ("label", "End")):
            with patch.dict(w.rows[1], {key: changed}):
                self.assertFalse(progress.checked_clock(w, actions))
        with patch.dict(w.at, window_id=55):
            self.assertFalse(progress.checked_clock(w, actions))
        self.assertFalse(progress.checked_clock(w, actions * 2))
        self.assertFalse(progress.checked_clock(w, [(dict(step, add=True), before)]))
        self.assertTrue(progress.checked_clock(w, actions))
        again = progress.before(w, step, "Set Start", "")
        w.rows[1]["value"] = "10:03"
        self.assertFalse(progress.checked_clock(w, [(dict(step, value="10:03"), again)]))

    def test_schedule_values_are_edits_not_clock_ticks(self):
        labels = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
        w = rig.Native(*(dict(role="Edit", label=month, value="09:00") for month in labels),
                       title="Schedule", app="practice.exe", url="")
        expected = [dict(id=i, value=f"10:{i:02}") for i in range(1, 13)]
        def plan(text):
            n = len(p.brain.prompts)
            if n <= len(expected):
                # A native read replaces the rows. Preserve the initial view
                # so a write cannot also change the proof of the old values.
                w.rows = {i: dict(row) for i, row in w.rows.items()}
                return [dict(do="set", **expected[n-1]), dict(do="look")]
            return [dict(do="done", expect=expected)]
        p, d = planner(w, plan)
        result = p.run("Set the twelve schedule fields to 10:01 through 10:12 in order.", w, pilot.LOCAL_TURNS, d)
        self.assertEqual((result["status"], result["calls"], len(result["steps"])), ("done", 13, 12), result["say"])
        self.assertEqual([r["value"] for r in w.body], [x["value"] for x in expected])

    def test_named_timecode_navigation(self):
        for button, field, direction, timed, stop in (
                ("Next cue", "Cue start", 1, True, False),
                ("Next cue", "Cue start", 1, False, False),
                ("Previous marker", "Marker time", -1, True, False),
                ("Next cue", "Cue start", 1, True, True)):
            with self.subTest(button=button, timed=timed, stop=stop):
                w = Stage()
                w.title = "Subtitle editor"
                def value(n):
                    seconds = n if direction == 1 else 24 - n
                    return f"00:00:{seconds:02}" if timed else f"Cue {seconds}"
                w.rows[1]["label"] = button
                w.rows[2].update(role="Edit", label=field, value=value(0))
                def click(row):
                    w.did.append(row["label"])
                    w.rows = {**w.rows, 2: dict(w.rows[2], value=value(len(w.did)))}
                    if stop and len(w.did) == 4:
                        p.halted = True
                w.click = click
                def plan(text):
                    if len(w.did) < 12:
                        return [dict(do="click", id=1), dict(do="look")]
                    return [dict(do="done", expect=[dict(id=2, value=value(12))])]
                p, d = planner(w, plan)
                command = "Advance through the cues using Next cue" if direction == 1 else "Press Previous marker"
                result = p.run(f"{command} until {field} reads {value(12)}.", w, pilot.LOCAL_TURNS, d)
                self.assertEqual(w.did, [button] * (4 if stop else 12))
                self.assertEqual(result["status"], "stopped" if stop else "done", result["say"])

    def test_native_timecode_caption_is_not_a_second_field(self):
        goal = "Use Next cue until Cue start reads 00:00:12."
        w = rig.Native(dict(role="Text", label="Cue start"),
                       dict(role="Edit", label="Cue start", value="00:00:00"),
                       dict(role="Button", label="Next cue"),
                       dict(role="Edit", label="Playback clock", value="00:00:00"),
                       title="Subtitle editor", app="practice.exe", url="")
        step, progress = dict(do="click", id=3), horizon.Progress(w)
        for n in range(1, 13):
            prior = progress.before(w, step, goal, "")
            self.assertIsNotNone(prior)
            actions = [(step, prior)]
            w.rows[4]["value"] = f"00:00:{n:02}"
            self.assertFalse(progress.checked_clock(w, actions))
            w.rows[2]["value"] = f"00:00:{n:02}"
            self.assertFalse(progress.update(w, True, [], 0))
            if n == 1:
                with patch.object(w, "read_out", False, create=True):
                    self.assertIsNone(progress.before(w, step, goal, ""))
                    self.assertFalse(progress.checked_clock(w, actions))
                for change in (dict(role="Edit"), dict(value="00:00:03"), dict(role="Button", label="Next cue")):
                    with patch.dict(w.rows[1], change):
                        self.assertIsNone(progress.before(w, step, goal, ""), change)
                        self.assertFalse(progress.checked_clock(w, actions), change)
            self.assertTrue(progress.checked_clock(w, actions))

    def test_only_a_closer_matching_timecode_counts(self):
        goal = "Use Next cue until Cue start reads 00:00:12."
        w, step = Stage(), dict(do="click", id=1)
        w.rows[1]["label"] = "Next cue"
        w.rows[2].update(role="Edit", label="Cue start", value="00:00:08")
        w.rows[3] = dict(w.rows[2], id=3, label="Playback clock")
        progress = horizon.Progress(w)
        before = lambda: progress.before(w, step, goal, "")
        prior = before()
        self.assertIsNotNone(prior)
        self.assertIsNone(progress.before(w, step, "Type " + goal, ""))
        self.assertIsNone(progress.before(w, step, goal.replace("Cue start", "Playback clock"), ""))
        self.assertIsNone(progress.before(w, step, goal.replace("Next", "Previous"), ""))
        actions = [(step, prior)]
        w.rows[3]["value"] = "00:00:09"
        self.assertFalse(progress.update(w, True, [], 0))
        self.assertFalse(progress.checked_clock(w, actions))  # only the clock ticked
        w.rows[2]["value"] = "00:00:09"
        for row, change in ((1, dict(label="Other")), (2, dict(enabled=False)), (2, dict(is_password=True)),
                            (2, dict(id=4)), (2, dict(value="00:00:13")), (3, dict(label="Cue start"))):
            with patch.dict(w.rows[row], change):
                self.assertFalse(progress.checked_clock(w, actions), change)
        with patch.object(w, "url", w.url + "/other"):
            self.assertFalse(progress.checked_clock(w, actions))
        with patch.object(w, "partial", True, create=True):
            self.assertIsNone(before())
            self.assertFalse(progress.checked_clock(w, actions))
        with patch.object(w, "url", ""), patch.object(w, "old", True, create=True):
            self.assertIsNone(before())
        self.assertFalse(progress.checked_clock(w, [(dict(step, id=2), prior)]))
        self.assertFalse(progress.checked_clock(w, actions * 2))
        self.assertTrue(progress.checked_clock(w, actions))
        progress.extend(horizon.MOST, w, actions, goal, "")
        self.assertEqual(progress.limit, horizon.MOST)
        for seconds, counts in ((8, False), (9, False), (10, True), (12, True), (13, False)):
            prior = before()
            w.rows[2]["value"] = f"00:00:{seconds:02}"
            self.assertEqual(progress.checked_clock(w, [(step, prior)]), counts)

    def test_a_page_that_never_stands_still_ends_in_a_question(self):
        w = Stage()
        p, d = planner(w, lambda text: "click 1\nlook\n")
        with patch.object(horizon, "MOST", 12):
            result = p.run(WORK, w, pilot.LOCAL_TURNS, d)
        self.assertEqual((result["status"], len(w.did)), ("ask", 12))
        self.assertIn("Should I go on?", result["say"])

    def test_confirmed_work_can_cross_the_limit(self):
        for goal, edit, status in (("Change each label", True, "done"),
                                   ("Finish rendering all 18 layers", False, "done"),
                                   ("Keep working on the render until I say stop", False, "waiting"),
                                   ("Watch and click Adjust on each new layer until I say stop", False, "waiting")):
            with self.subTest(goal=goal), patch.object(horizon, "MOST", 12):
                w = Stage()
                if edit:
                    w.rows[1].update(role="Edit", label="Notes")
                    def write(row, value):
                        w.rows = {**w.rows, row["id"]: dict(row, value=value)}       # keep the first view intact for the final proof
                    w.set = write
                def plan(text):
                    n = len(p.brain.prompts)
                    if n <= 18:
                        change = dict(do="set", id=1, value=f"Label {n}") if edit else dict(do="click", id=1)
                        return [change, dict(do="look")]
                    check = dict(id=1, value="Label 18") if edit else dict(shows="Rendered layer 18")
                    return [dict(do="done", expect=[check])] if status == "done" else "look wait\n"
                p, d = planner(w, plan)
                result = p.run(goal, w, pilot.LOCAL_TURNS, d)
                self.assertEqual((result["status"], result["calls"], len(result["steps"])), (status, 19, 18))
                self.assertEqual(w.rows[1]["value"] if edit else w.words, "Label 18" if edit else "Rendered layer 18")

    def render_layers(self, layer, max_calls, stop_at=None):
        w = Stage()
        w.mark("Rendered layer 0")
        def click(row):
            w.did.append(row["label"])
            w.mark(f"Rendered layer {layer(len(w.did))}")
        w.click = click
        def plan(text):
            if len(w.did) == stop_at:
                p.halted = True    # Stop while the next click is being planned
            if w.words == "Rendered layer 600":
                return [dict(do="done", expect=[dict(shows=w.words)])]
            return "click 1\nlook\n"
        p, d = planner(w, plan)
        p.brain.max_calls = max_calls
        with patch.object(pilot, "time", PageClock()):
            result = p.run("Finish rendering all 600 layers", w, pilot.LOCAL_TURNS, d)
        self.assertLessEqual(len(p.brain.prompts), max_calls, (len(w.did), w.words))
        self.assertEqual(set(w.did), {"Adjust"})
        return result, w

    def test_repeated_layers_outliving_recent_scenes_do_not_renew_turns(self):
        result, w = self.render_layers(lambda n: n % 98, 160)
        self.assertIn(result["status"], ("unverified", "ask"))
        self.assertGreaterEqual(len(w.did), 98)
        self.assertLessEqual(len(w.did), 97 + horizon.PATIENCE)

    def test_one_layer_cannot_prove_the_requested_total(self):
        for kind in ("early", "changed", "first reply", "wrong answer", "recover"):
            with self.subTest(kind=kind):
                w = Stage()
                w.mark("Rendered layer 0")
                early = False
                def plan(text):
                    nonlocal early
                    n = len(w.did)
                    if kind == "first reply" and not n:
                        return [dict(do="click", id=1), dict(do="done", say="Finished.", expect=[dict(shows="Rendered layer 1")])]
                    if n >= (1 if kind == "first reply" else 3) and not (kind == "recover" and early and n < 12):
                        early = True
                        check = dict(changed=0) if kind == "changed" else dict(shows=w.words)
                        return [dict(do="answer" if kind == "wrong answer" else "done", say="Finished.", expect=[check])]
                    return "click 1\nlook\n"
                p, d = planner(w, plan)
                p.brain.max_calls = 19
                with patch.object(pilot, "time", PageClock()):
                    result = p.run("Finish rendering all 12 layers", w, pilot.LOCAL_TURNS, d)
                if kind == "recover":
                    self.assertEqual((result["status"], len(w.did)), ("done", 12))
                    self.assertIn("3 of 12", p.brain.prompts[4])
                else:
                    self.assertIn(result["status"], ("unproven", "unverified"))
                    self.assertEqual(len(w.did), 1 if kind == "first reply" else 3)
                    self.assertIn(f"{len(w.did)} of 12", result["say"])
                    self.assertNotIn("Finished", result["say"])

    def test_only_the_latest_press_approval_blocks_a_batch_retry(self):
        for approved in (1, 2):
            with self.subTest(approved=approved):
                w, asked = Stage(), []
                w.mark("Rendered layer 0")

                def plan(text):
                    if len(p.brain.prompts) == 3 or len(w.did) == 3:
                        return [dict(do="done", say="Finished.", expect=[dict(shows=w.words)])]
                    return "click 1\nlook\n"

                p, d = planner(w, plan)
                p.brain.max_calls = 6
                p.risk = lambda *a: "Adjust this layer" if len(w.did) + 1 == approved else None
                p.approve = lambda *a: asked.append(len(w.did) + 1) or True
                with patch.object(pilot, "time", PageClock()):
                    result = p.run("Render 3 layers", w, pilot.LOCAL_TURNS, d)
                self.assertEqual(asked, [approved])
                if approved == 1:
                    self.assertEqual((result["status"], w.did, w.words), ("done", ["Adjust"] * 3, "Rendered layer 3"))
                    self.assertIn("2 of 3", p.brain.prompts[3])
                else:
                    self.assertEqual((len(p.brain.prompts), w.did), (3, ["Adjust"] * 2))
                    self.assertIn(result["status"], ("unproven", "unverified"))
                    self.assertNotIn("Finished", result["say"])

    def test_another_three_layers_are_counted_from_the_starting_layer(self):
        for goal in ("Render another 3 layers", "Render another 3 layers in Practice",
                     'Render another 3 layers in "Practice"'):
            with self.subTest(goal=goal):
                self.check_another_three_layers(goal)

    def check_another_three_layers(self, goal):
        w = Stage()
        w.mark("Rendered layer 2")
        early = False

        def click(row):
            w.did.append(row["label"])
            w.mark(f"Rendered layer {2 + len(w.did)}")

        def plan(text):
            nonlocal early
            if w.words == "Rendered layer 3" and not early:
                early = True
                return [dict(do="done", say="Finished.", expect=[dict(shows=w.words)])]
            if len(w.did) < 3:
                return "click 1\nlook\n"
            return [dict(do="done", expect=[dict(shows="Rendered layer 5")])]

        w.click = click
        p, d = planner(w, plan)
        p.brain.max_calls = 6
        with patch.object(pilot, "time", PageClock()):
            result = p.run(goal, w, pilot.LOCAL_TURNS, d)
        self.assertTrue(early)
        self.assertEqual((result["status"], len(w.did), w.words), ("done", 3, "Rendered layer 5"))

    def test_a_rollback_after_three_extra_layers_cannot_reopen_the_batch(self):
        w = Stage()
        count = lambda n: f"Rendered layer {n} of 12"
        w.mark(count(2))
        observed = []

        def click(row):
            w.did.append(w.words)
            w.mark(count(2 + len(w.did)))

        def plan(text):
            observed.append(w.words)
            if len(w.did) < 2:
                return "click 1\nlook\n"
            if len(w.did) == 2:
                return "click 1\nclick 1\nlook\n"  # The second click is already queued.
            if len(w.did) > 3:
                return [dict(do="fail", say="An extra press was dispatched.")]
            if w.words == count(5):
                w.mark("Saving preview")
                return "look\n"
            if w.words == "Saving preview":
                w.mark(count(4))
                return "look\n"
            return "click 1\nlook\n"  # A fresh plan after the rollback.

        w.click = click
        p, d = planner(w, plan)
        p.brain.max_calls = 7
        clock = Mock(wraps=time)
        clock.perf_counter.side_effect = range(11, 1000, 11)  # Let the preview wait expire without sleeping.
        with patch.object(pilot, "time", PageClock()), patch.object(pilot.proof, "time", clock):
            result = p.run("Render another 3 layers", w, pilot.LOCAL_TURNS, d)
        self.assertEqual(observed, [count(2), count(3), count(4), count(5), "Saving preview", count(4)])
        self.assertEqual(w.did, [count(2), count(3), count(4)])
        self.assertIn(result["status"], ("unproven", "unverified"))

    def test_relative_counts_require_an_unchanged_capacity(self):
        for goal, initial, seen, expected in (
                ("Render the next 3 layers", "Rendered layer 8 of 12", "Rendered layer 9 of 12", 3),
                ("Render 3 more layers", "Rendered layer 8 of 12", "Rendered layer 9 of 12", 3),
                ("Render another 3 layers", "Rendered layer 8 of 12", "Rendered layer 9 of 30", 1),
                ("Render another 3 layers", "Rendered layer 8 of 12", "Rendered layer 9", 1),
                ("Render another 3 layers", "Rendered layer 8 of 12", "Rendered layer 7 of 12", 1),
                ("Render another 3 layers", "Rendered layer 8 of 10", "", 0),
                ("Render another 3 layers", "No starting count", "", 0)):
            with self.subTest(goal=goal, initial=initial, seen=seen):
                w = Stage()
                w.mark(initial)

                def click(row):
                    w.did.append(row["label"])
                    w.mark(seen if len(w.did) == 1 else f"Rendered layer {8 + len(w.did)} of 12")

                def plan(text):
                    if len(w.did) < 3:
                        return "click 1\nlook\n"
                    return [dict(do="done", expect=[dict(shows=w.words)])]

                w.click = click
                p, d = planner(w, plan)
                p.brain.max_calls = 5
                with patch.object(pilot, "time", PageClock()):
                    result = p.run(goal, w, pilot.LOCAL_TURNS, d)
                self.assertEqual(len(w.did), expected)
                if expected == 3:
                    self.assertEqual((result["status"], w.words), ("done", "Rendered layer 11 of 12"))
                else:
                    self.assertEqual(result["status"], "unproven")

    def test_a_saved_preview_cannot_replace_the_missing_layer_count(self):
        for kind in ("done", "answer", "restored", "retry"):
            with self.subTest(kind=kind):
                w = Stage()
                w.mark("Rendered layer 2")
                last = "Rendered layer 12" if kind == "restored" else "Preview saved"

                def click(row):
                    w.did.append(row["label"])
                    w.mark("Saving preview" if len(w.did) == 1 else last)

                def plan(text):
                    if not w.did or kind == "retry":
                        return "click 1\nlook\n"
                    if w.words == "Saving preview":
                        w.mark(last)  # A passive update, without another press.
                        return "look\n"
                    return [dict(do="answer" if kind == "answer" else "done", say="All 12 rendered.", expect=[dict(shows=last)])]

                w.click = click
                p, d = planner(w, plan)
                p.brain.max_calls = 4
                with patch.object(pilot, "time", PageClock()):
                    result = p.run("Render 12 layers", w, pilot.LOCAL_TURNS, d)
                self.assertEqual((len(w.did), w.words), (1, "Saving preview" if kind == "retry" else last))
                if kind == "restored":
                    self.assertEqual(result["status"], "done")
                else:
                    self.assertIn(result["status"], ("unproven", "unverified"))
                    self.assertNotIn("All 12 rendered", result["say"])
                    self.assertFalse(result.get("proof"))

    def test_the_first_render_count_must_not_come_from_chat(self):
        for source in ("RenderStatus", "Chat"):
            with self.subTest(source=source):
                w = Stage()
                w.app, w.url = "practice.exe", ""
                w.rows[2].update(element_index=2, automation_id="RenderStatus")
                w.rows[3] = dict(w.rows[2], id=3, element_index=3, automation_id="Chat",
                                 label="Waiting for a message", at=(450, 80, 650, 110))
                observed = []

                def read():
                    w.old = False
                    return w

                def click(row):
                    w.did.append(row["label"])
                    w.rows[2]["label"] = "Saving preview"

                def plan(text):
                    observed.append((w.rows[2]["label"], w.rows[3]["label"]))
                    if not w.did:
                        return "click 1\nlook\n"
                    if len(observed) == 2:
                        w.rows[2 if source == "RenderStatus" else 3]["label"] = "Rendered layer 12"
                        return "look\n"
                    return [dict(do="done", say="All 12 rendered.", expect=[dict(shows="Rendered layer 12")])]

                w.read, w.click = read, click
                p, d = planner(w, plan)
                p.brain.max_calls = 4
                clock = Mock(wraps=time)
                clock.perf_counter.side_effect = range(11, 1000, 11)
                with patch.object(pilot, "time", PageClock()), patch.object(pilot.proof, "time", clock):
                    result = p.run("Render all 12 layers", w, pilot.LOCAL_TURNS, d)
                self.assertEqual(w.did, ["Adjust"])
                self.assertEqual(observed[:2], [("Ready", "Waiting for a message"), ("Saving preview", "Waiting for a message")])
                self.assertIn("Rendered layer 12", observed[2])
                if source == "RenderStatus":
                    self.assertEqual(result["status"], "done")
                else:
                    self.assertIn(result["status"], ("unproven", "unverified"))
                    self.assertNotIn("All 12 rendered", result["say"])
                    self.assertFalse(result.get("proof"))

    def test_chat_cannot_replace_the_render_counter(self):
        for source, counter_id, chat_id in (
                ("counter", "RenderStatus", "Chat"), ("chat", "RenderStatus", "Chat"),
                ("chat reusing index", "RenderStatus", "Chat"),
                ("counter", "", ""), ("chat reusing index", "", ""), ("chat", "Status", "Status")):
            with self.subTest(source=source, counter_id=counter_id, chat_id=chat_id):
                w = Stage()
                w.app, w.url = "practice.exe", ""
                # This stand-in uses a native document (no URL). A successful
                # native read refreshes the rows and clears the old flag.
                def read():
                    w.old = False
                    return w

                w.read = read
                w.rows[2].update(element_index=2, automation_id=counter_id, label="Rendered layer 11")
                w.rows[3] = dict(w.rows[2], id=3, element_index=3, automation_id=chat_id, label="Waiting for a message",
                                 at=(450, 80, 650, 110))

                def click(row):
                    w.did.append(row["label"])
                    if source == "counter":
                        w.rows[2] = dict(w.rows[2], label="Rendered layer 12")
                    else:
                        # The render status disappeared. Re-enumeration may give its number to Chat.
                        del w.rows[2]
                        i = 2 if source == "chat reusing index" else 3
                        w.rows[i] = dict(w.rows.pop(3), id=i, element_index=i, label="Rendered layer 12")

                def plan(text):
                    if not w.did:
                        return "click 1\nlook\n"
                    return [dict(do="done", say="All 12 rendered.", expect=[dict(shows="Rendered layer 12")])]

                w.click = click
                p, d = planner(w, plan)
                p.brain.max_calls = 4
                with patch.object(pilot, "time", PageClock()):
                    result = p.run("Render 12 layers", w, pilot.LOCAL_TURNS, d)
                self.assertEqual(w.did, ["Adjust"])
                self.assertTrue(w.holds(dict(shows="Rendered layer 12")))
                if source == "counter":
                    self.assertEqual(result["status"], "done")
                else:
                    self.assertIn(result["status"], ("unproven", "unverified"))
                    self.assertNotIn("All 12 rendered", result["say"])
                    self.assertFalse(result.get("proof"))

    def test_a_layer_number_alone_cannot_prove_the_batch_total(self):
        for label in ("Rendered layer #12", "Rendered 12 of 12 layers"):
            with self.subTest(label=label):
                w = Stage()

                def click(row):
                    w.did.append(row["label"])
                    w.mark(label)

                def plan(text):
                    if not w.did:
                        return "click 1\nlook\n"
                    return [dict(do="done", say="All 12 rendered.", expect=[dict(shows=label)])]

                w.click = click
                p, d = planner(w, plan)
                p.brain.max_calls = 4
                with patch.object(pilot, "time", PageClock()):
                    result = p.run("Render all 12 layers", w, pilot.LOCAL_TURNS, d)
                self.assertEqual((w.did, w.words), (["Adjust"], label))
                self.assertTrue(w.holds(dict(shows=label)))
                if label == "Rendered 12 of 12 layers":
                    self.assertEqual(result["status"], "done")
                else:
                    self.assertIn(result["status"], ("unproven", "unverified"))
                    self.assertNotIn("All 12 rendered", result["say"])
                    self.assertFalse(result.get("proof"))

    def test_consecutive_layer_numbers_do_not_earn_more_turns(self):
        goal, step = "Render all 12 layers", dict(do="click", id=1)
        for pattern, earns in (("Rendered layer #{}", False), ("Rendered {} of 12 layers", True)):
            with self.subTest(pattern=pattern):
                w = Stage()
                w.mark(pattern.format(11))
                progress = horizon.Progress(w)
                progress.view(w, goal)
                prior = progress.snapshot(w, step, goal, "")
                w.mark(pattern.format(12))
                actions = [(step, prior)] if prior else []
                self.assertEqual(progress.extend(horizon.MOST, w, actions, goal, ""), earns)
                self.assertEqual(progress.limit > horizon.MOST, earns)

    def test_render_count_before_the_unit_must_reach_the_requested_total(self):
        for n in (4, 12):
            with self.subTest(n=n):
                w = Stage()
                w.mark(f"Rendered {n - 1} of 12 layers")

                def click(row):
                    w.did.append(row["label"])
                    w.mark(f"Rendered {n} of 12 layers")

                def plan(text):
                    if not w.did:
                        return "click 1\nlook\n"
                    return [dict(do="done", say="All 12 rendered.", expect=[dict(shows=w.words)])]

                w.click = click
                p, d = planner(w, plan)
                p.brain.max_calls = 4
                with patch.object(pilot, "time", PageClock()):
                    result = p.run("Render 12 layers", w, pilot.LOCAL_TURNS, d)
                self.assertEqual((w.did, w.words), (["Adjust"], f"Rendered {n} of 12 layers"))
                if n == 12:
                    self.assertEqual(result["status"], "done")
                else:
                    self.assertIn(result["status"], ("unproven", "unverified"))
                    self.assertNotIn("All 12 rendered", result["say"])
                    self.assertFalse(result.get("proof"))

    def test_an_unrelated_counter_does_not_block_done(self):
        w = Stage()
        w.mark("Rendered layer 0")
        p, d = planner(w, lambda t: "click 1\nlook\n" if len(w.did) < 3 else
                       [dict(do="done", expect=[dict(shows="Rendered layer 3")])])
        with patch.object(pilot, "time", PageClock()):
            result = p.run("Click Adjust three times. Do not render 12 layers.", w, pilot.LOCAL_TURNS, d)
        self.assertEqual((result["status"], len(w.did)), ("done", 3))

    def test_batch_proof_needs_a_fresh_counter_bound_to_this_job(self):
        w, step = Stage(), dict(do="click", id=1)
        w.url = ""  # Native rows stay stale until the next successful read.
        w.title = "Scene B"
        goal = "Render 12 layers"
        w.mark("Rendered layer 2")
        prior = horizon.Progress.before(w, step, goal, "")
        w.mark("Rendered layer 3")
        p = horizon.Progress(w)
        self.assertFalse(p.incomplete_batch(w, goal))
        p.clicked(prior)
        self.assertFalse(p.incomplete_batch(w, goal)[0])
        self.assertIn("3 of 12", p.incomplete_batch(w, goal)[1])
        p.extend(1, w, [(step, prior)], goal, "")
        self.assertTrue(p.incomplete_batch(w, goal)[0])
        for text in ("Render 12 layers in Scene A", "Search for how to render 12 layers",
                     "Click Adjust and type render 12 layers", "Stop rendering 12 layers",
                     "Render 12 layers, then don't render 12 layers", 'Type "render 12 layers"'):
            other = horizon.Progress(w)
            w.mark("Rendered layer 2")
            previous = other.before(w, step, text, "")
            w.mark("Rendered layer 3")
            if previous:
                other.clicked(previous)
            self.assertFalse(other.incomplete_batch(w, text), text)
        for attr, value in (("read_out", False), ("partial", True), ("old", True)):
            with patch.object(w, attr, value, create=True):
                self.assertFalse(p.incomplete_batch(w, goal)[0], attr)
                self.assertNotIn("3 of 12", p.incomplete_batch(w, goal)[1], attr)
        w.at["window_id"] = 9
        self.assertFalse(p.incomplete_batch(w, goal)[0])

    def test_conflicting_counts_cannot_trigger_another_click(self):
        for reason in ("different total", "two counters", "consequential action", "confirmation"):
            with self.subTest(reason=reason):
                w = Stage()
                submit = reason == "consequential action"
                verb = "Submitted order" if submit else "Rendered layer"
                if reason == "confirmation":
                    w.rows[1]["label"] = "Confirm"
                w.mark(f"{verb} 0")
                def click(row):
                    w.did.append(row["label"])
                    w.mark(f"{verb} 1" + (" of 1" if reason == "different total" else ""))
                    if reason == "two counters":
                        w.rows[3] = dict(w.rows[2], element_index=3, label="Rendered layer 2")
                w.click = click
                def plan(text):
                    if len(p.brain.prompts) == 2:
                        return [dict(do="done", say="Finished.", expect=[dict(shows=w.words)])]
                    return "click 1\nlook\n"
                p, d = planner(w, plan)
                p.approve = lambda *a, **kw: True
                p.brain.max_calls = 5
                with patch.object(pilot, "time", PageClock()):
                    result = p.run("Submit 12 orders" if submit else "Render 12 layers", w, pilot.LOCAL_TURNS, d)
                self.assertEqual((len(p.brain.prompts), len(w.did), result["status"]), (2, 1, "unproven"))

    def test_misleading_layer_receipts_never_invite_a_retry(self):
        for reason in ("late", "jump", "wrong total", "partial", "unchanged", "backward", "mixed", "slash"):
            with self.subTest(reason=reason):
                w = Stage()
                if reason != "late":
                    w.mark("Rendered layer 0")

                def click(row):
                    w.did.append(row["label"])
                    n = len(w.did)
                    w.mark(f"Rendered layer {n}")
                    if n == 1:
                        if reason == "jump":
                            w.mark("Rendered layer 3")
                        elif reason == "wrong total":
                            w.mark("Rendered layer 12 of 20")
                        elif reason == "slash":
                            w.mark("Rendered layers 3/12")
                        elif reason == "mixed":
                            w.rows[3] = dict(w.rows[2], id=3, element_index=3, label="Rendered layer 0")
                    elif reason == "partial":
                        w.partial = True
                    else:
                        w.mark("Rendered layer 1" if reason == "unchanged" else "Rendered layer 0")

                def plan(text):
                    if len(w.did) == steps and len(p.brain.prompts) == steps + 1:
                        return [dict(do="done", say="All 12 rendered.", expect=[dict(shows=w.words)])]
                    return "click 1\nlook\n"

                steps = 2 if reason in ("partial", "unchanged", "backward") else 1
                w.click = click
                p, d = planner(w, plan)
                p.brain.max_calls = steps + 3
                with patch.object(pilot, "time", PageClock()):
                    result = p.run("Render 12 layers", w, pilot.LOCAL_TURNS, d)
                self.assertEqual((len(w.did), len(p.brain.prompts)), (steps, steps + 1))
                self.assertIn(result["status"], ("unproven", "unverified"))
                self.assertNotIn("All 12 rendered", result["say"])

    def test_a_jump_then_a_rebound_cannot_invite_another_press(self):
        w = Stage()
        w.mark("Rendered layers 0/12")

        def click(row):
            w.did.append(row["label"])
            n = len(w.did)
            w.mark(f"Rendered layers {8 if n != 2 else 7}/12")
            w.title = f"Preview {n}"  # A different scene even on the second visit to 8.

        def plan(text):
            if len(p.brain.prompts) == 4:
                return [dict(do="done", say="Finished.", expect=[dict(shows=w.words)])]
            if len(w.did) > 3:
                return [dict(do="fail", say="An extra press was dispatched.")]
            return "click 1\nlook\n"

        w.click = click
        p, d = planner(w, plan)
        p.brain.max_calls = 6
        with patch.object(pilot, "time", PageClock()):
            result = p.run("Render 12 layers", w, pilot.LOCAL_TURNS, d)
        self.assertEqual((len(w.did), len(p.brain.prompts), w.words), (3, 4, "Rendered layers 8/12"))
        self.assertIn(result["status"], ("unproven", "unverified"))
        self.assertNotIn("Finished", result["say"])

    def test_the_initial_count_is_a_floor_for_renewal(self):
        w, step, goal = Stage(), dict(do="click", id=1), "Render 12 layers"
        w.mark("Rendered layers 8/12")
        progress = horizon.Progress(w)
        for calls, n in enumerate((7, 8, 9), horizon.MOST):
            prior = progress.before(w, step, goal, "")
            progress.clicked(prior)
            w.mark(f"Rendered layers {n}/12")
            progress.extend(calls, w, [(step, prior)], goal, "")
            self.assertEqual(progress.limit, calls + horizon.PATIENCE if n == 9 else horizon.MOST, n)
            self.assertEqual(progress.incomplete_batch(w, goal)[0], n == 9, n)

    def test_a_partial_count_and_an_unrelated_change_cannot_prove_completion(self):
        w = Stage()
        w.mark("Rendered layers 3/12")
        w.partial = True
        w.rows[3] = dict(w.rows[2], id=3, label="Preview pending")

        def plan(text):
            w.rows = {**w.rows, 3: dict(w.rows[3], label="Preview ready")}
            return [dict(do="done", say="All 12 rendered.", expect=[dict(shows="Preview ready")])]

        p, d = planner(w, plan)
        p.brain.max_calls = 3
        with patch.object(pilot, "time", PageClock()):
            result = p.run("Render 12 layers", w, pilot.LOCAL_TURNS, d)
        self.assertIn(result["status"], ("unproven", "unverified"))
        self.assertNotIn("All 12 rendered", result["say"])
        self.assertFalse(result.get("proof"))
        self.assertFalse(w.did)

    def test_a_delayed_final_count_is_read_without_replaying_the_click(self):
        for outcome in ("done", "stopped", "unchanged"):
            with self.subTest(outcome=outcome):
                w, reads = Stage(), []
                w.mark("Rendered layers 11/12")

                def read():
                    if w.did:
                        if len(reads) == 1 and outcome != "unchanged":
                            w.mark("Rendered layers 12/12")
                            if outcome == "stopped":
                                p.halted = True  # Stop arrived during the read that would prove success.
                        reads.append(w.words)
                        if len(reads) > 128:
                            p.halted = True  # Bound a broken polling loop in the fixture.
                    return w

                w.read = read
                w.click = lambda row: w.did.append(row["label"])
                check = dict(shows="Rendered layers 12/12")
                p, d = planner(w, lambda _: [dict(do="click", id=1), dict(do="done", expect=[check])])
                p.brain.max_calls = 2
                with patch.object(pilot, "time", PageClock()):
                    result = p.run("Render 12 layers", w, pilot.LOCAL_TURNS, d)
                self.assertEqual((len(p.brain.prompts), w.did), (1, ["Adjust"]))
                self.assertGreaterEqual(len(reads), 2)
                self.assertLessEqual(len(reads), 128)
                self.assertEqual(reads[0], "Rendered layers 11/12")
                if outcome == "unchanged":
                    self.assertIn(result["status"], ("unproven", "unverified"))
                else:
                    self.assertEqual((result["status"], reads[1]), (outcome, "Rendered layers 12/12"))
                self.assertEqual(result.get("proof") or [], [check] if outcome == "done" else [])

    def test_a_same_reply_completion_reads_the_last_click_before_deciding(self):
        for outcome in ("stopped", "unproven", "done"):
            with self.subTest(outcome=outcome):
                w = Stage()
                w.mark("Rendered layer 0")
                read = w.read
                def update(*args, **kw):
                    if len(w.did) == 2:
                        if outcome == "stopped":
                            p.halted = True
                        w.mark("Rendered layer 12")
                    return read(*args, **kw)

                def plan(text):
                    if len(w.did) == 1:
                        check = dict(shows="Rendered layer 12") if outcome == "done" else dict(changed=0)
                        return [dict(do="click", id=1), dict(do="done", say="Finished.", expect=[check])]
                    return "click 1\nlook\n"

                w.read = update
                p, d = planner(w, plan)
                p.brain.max_calls = 4
                with patch.object(pilot, "time", PageClock()):
                    result = p.run("Render 12 layers", w, pilot.LOCAL_TURNS, d)
                self.assertEqual((len(w.did), len(p.brain.prompts)), (2, 2))
                self.assertEqual(result["status"], outcome)
                if outcome == "unproven":
                    self.assertIn("12 of 12", result["say"])

    def test_cold_batch_claim_needs_the_requested_total(self):
        for kind in ("done", "answer"):
            for label in ("Rendered layer 3", "Rendered layer 12 of 20", "Rendered layers 13/12", "two counters"):
                with self.subTest(kind=kind, label=label):
                    w = Stage()
                    w.mark("Rendered layer 12" if label == "two counters" else label)
                    if label == "two counters":
                        w.rows[3] = dict(w.rows[2], id=3, element_index=3, label="Rendered layer 3")
                    p, d = planner(w, lambda _: [dict(do=kind, say="Finished.", expect=[dict(shows=w.words)])])
                    p.brain.max_calls = 3
                    with patch.object(pilot, "time", PageClock()):
                        result = p.run("Render 12 layers", w, pilot.LOCAL_TURNS, d)
                    self.assertEqual(w.did, [])
                    self.assertIn(result["status"], ("unproven", "unverified"))
                    self.assertNotIn("Finished", result["say"])
                    self.assertFalse(result.get("proof"))

    def test_launcher_ready_does_not_claim_the_renderers_counter(self):
        for leave in (False, True):
            with self.subTest(leave=leave):
                launcher, renderer = Stage(), Stage()
                launcher.title = "Launcher"
                launcher.rows[2].update(automation_id="LauncherStatus", label="Ready")
                renderer.title, renderer.url = "Renderer", "https://practice.invalid/renderer"
                renderer.at = dict(pid=2, window_id=9)
                renderer.rows[2]["automation_id"] = "RenderStatus"
                renderer.mark("Rendered layers 10/12")

                def click(row):
                    renderer.did.append(row["label"])
                    renderer.mark(f"Rendered layers {10 + len(renderer.did)}/12")

                def plan(text):
                    if len(p.brain.prompts) == 1:
                        return [dict(do="open", app="Renderer")]
                    if leave and len(renderer.did) == 1:
                        return [dict(do="open", app="Launcher", say="Finished.")]
                    if len(renderer.did) < 2:
                        return "click 1\nlook\n"
                    return [dict(do="done", expect=[dict(shows="Rendered layers 12/12")])]

                renderer.click = click
                p, d = planner(launcher, plan)
                p.brain.max_calls = 5
                d.open = Mock(side_effect=[renderer, launcher])
                d.current = lambda: p.window
                with patch.object(pilot, "time", PageClock()):
                    result = p.run("Render 12 layers", launcher, pilot.LOCAL_TURNS, d)
                d.open.assert_called_once_with("Renderer")
                self.assertFalse(launcher.did)
                self.assertIs(p.window, renderer)
                if leave:
                    self.assertEqual((renderer.did, renderer.words), (["Adjust"], "Rendered layers 11/12"))
                    self.assertIn(result["status"], ("unproven", "unverified"))
                else:
                    self.assertEqual((result["status"], renderer.did, renderer.words),
                                     ("done", ["Adjust"] * 2, "Rendered layers 12/12"))

    def test_opening_a_window_is_not_a_render_receipt(self):
        for case in ("ready", "during preparation", "late count", "different window"):
            with self.subTest(case=case):
                desktop, renderer = Stage(), Stage()
                desktop.title = "Desktop"
                desktop.mark("Loading")
                renderer.at = dict(pid=2, window_id=9)
                renderer.title = "Practice"
                renderer.mark("Ready")

                def plan(text):
                    if len(p.brain.prompts) == 1:
                        if case == "late count":
                            desktop.mark("Rendered layers 2/12")
                        return [dict(do="open", app="Practice", say="Finished.")]
                    if case == "different window":
                        renderer.at = dict(pid=2, window_id=10)
                        renderer.mark("Rendered layers 12/12")
                    return [dict(do="done", say="Finished.")]

                p, d = planner(desktop, plan)
                if case == "during preparation":
                    send = p.emit

                    def present(event, *args, **kw):
                        if event == "doing" and kw.get("step", {}).get("do") == "open":
                            desktop.mark("Rendered layers 2/12")
                        return send(event, *args, **kw)

                    p.emit = present
                p.brain.max_calls = 4
                d.open = Mock(return_value=renderer)
                d.current = lambda: p.window
                with patch.object(pilot, "time", PageClock()):
                    result = p.run("Render 12 layers", desktop, pilot.LOCAL_TURNS, d)
                if case in ("late count", "during preparation"):
                    d.open.assert_not_called()
                else:
                    d.open.assert_called_once_with("Practice")
                self.assertFalse(desktop.did or renderer.did)
                self.assertIn(result["status"], ("ask", "unproven", "unverified", "stopped"))
                self.assertNotIn("Finished", result["say"])

    def test_named_extra_layers_start_in_the_requested_renderer(self):
        goal = "Render another 3 layers in Practice"
        for case in ("match", "wrong request", "wrong app opened", "different window"):
            with self.subTest(case=case):
                desktop = rig.Native(title="Desktop", app="explorer.exe", url="")
                renderer = Stage()
                renderer.at = dict(pid=2, window_id=9)
                renderer.title = "Other" if case == "wrong app opened" else "Practice"
                renderer.mark("Rendered layer 2 of 12")

                def click(row):
                    renderer.did.append(renderer.words)
                    renderer.mark(f"Rendered layer {2 + len(renderer.did)} of 12")

                def plan(text):
                    if len(p.brain.prompts) == 1:
                        return [dict(do="open", app="Other" if case == "wrong request" else "Practice")]
                    if case == "different window" and len(renderer.did) == 1:
                        # A second window of the same app has the same title and control layout.
                        renderer.at = dict(pid=2, window_id=10)
                        renderer.mark("Rendered layer 5 of 12")
                    elif len(renderer.did) < 3:
                        return "click 1\nlook\n"
                    return [dict(do="done", say="Finished.", expect=[dict(shows="Rendered layer 5 of 12")])]

                renderer.click = click
                p, d = planner(desktop, plan)
                p.brain.max_calls = 6
                d.open = Mock(return_value=renderer)
                d.current = lambda: p.window
                with patch.object(pilot, "time", PageClock()):
                    result = p.run(goal, desktop, pilot.LOCAL_TURNS, d)
                self.assertFalse(desktop.did)
                if case == "wrong request":
                    d.open.assert_not_called()
                else:
                    d.open.assert_called_once_with("Practice")
                if case == "match":
                    self.assertEqual(renderer.did, [f"Rendered layer {n} of 12" for n in (2, 3, 4)])
                    self.assertEqual((result["status"], renderer.words), ("done", "Rendered layer 5 of 12"))
                else:
                    self.assertEqual(renderer.did, ["Rendered layer 2 of 12"] if case == "different window" else [])
                    if case == "different window":
                        self.assertEqual((renderer.at["window_id"], renderer.words), (10, "Rendered layer 5 of 12"))
                    self.assertIn(result["status"], ("ask", "unproven", "unverified", "stopped"))
                    self.assertNotIn("Finished", result["say"])
                    self.assertFalse(result.get("proof"))

    def test_navigation_cannot_leave_an_incomplete_batch_and_claim_success(self):
        for step in (dict(do="open", app="Notepad"), dict(do="go", url="https://practice.invalid/elsewhere"),
                     dict(do="window", window=2), dict(do="tab", id=2)):
            with self.subTest(step=step):
                w, other = Stage(), Stage()
                w.mark("Rendered layers 3/12")
                other.title, other.url = "Unrelated", "https://practice.invalid/elsewhere"
                if step["do"] in ("open", "window"):
                    other.at = dict(pid=2, window_id=9)
                p, d = planner(w, lambda _: [dict(step, say="Finished.")])
                p.brain.max_calls = 3
                navigate = Mock(return_value=other)
                d.open = d.go = d.view = d.tab = navigate
                with patch.object(pilot, "time", PageClock()):
                    result = p.run("Render 12 layers", w, pilot.LOCAL_TURNS, d)
                navigate.assert_not_called()
                self.assertIn(result["status"], ("unproven", "unverified"))
                self.assertNotIn("Finished", result["say"])
                self.assertFalse(result.get("proof"))

    def test_batch_checks_follow_windows_read_together(self):
        from across import Across

        for case in ("already finished", "leave unfinished", "wrong renderer", "finish normally"):
            with self.subTest(case=case):
                source, other = Stage(), Stage()
                leaving = case in ("leave unfinished", "wrong renderer")
                source.title = "Renderer A" if leaving else "Transcript"
                if leaving:
                    source.mark("Rendered layers 3/12")
                other.title = "Transcript" if case == "leave unfinished" else "Renderer B"
                other.at, other.url = dict(window_id=9, pid=2), "https://practice.invalid/other"
                start = 12 if case == "already finished" else 11
                if case != "leave unfinished":
                    other.mark(f"Rendered layers {start}/12")

                def click(row):
                    other.did.append(row["label"])
                    other.mark(f"Rendered layers {start + len(other.did)}/12")

                def plan(text):
                    if len(p.brain.prompts) == 1:
                        switch = dict(do="window", window=2)
                        if case == "leave unfinished":
                            return [switch, dict(do="done", say="Finished.")]
                        if case == "already finished":
                            return [switch, dict(do="click", id=1), dict(do="look")]
                        return [switch, dict(do="look")]
                    if len(p.brain.prompts) == 2 and case in ("wrong renderer", "finish normally"):
                        return [dict(do="click", id=1), dict(do="look")]
                    return [dict(do="done", say="Finished.", expect=[dict(shows=other.words)])]

                other.click, other.look = click, other.read
                p, d = planner(source, plan)
                p.brain.max_calls = 4
                d.seen, d.numbers = [], {7: 1, 9: 2}
                d.windows = lambda: [dict(w.at, app_name="Practice.exe", title=w.title, minimized=False)
                                     for w in (source, other)]
                d.at = lambda info: {7: source, 9: other}[info["window_id"]]
                p.host = Fake(desktop=d, terppilot=p, owner=lambda do: None)
                p.host.across = Across(p.host)
                p.host.across.more = lambda *a, **kw: ""  # No native table lookup on synthetic windows.
                with patch.object(pilot, "time", PageClock()):
                    result = p.run("Render 12 layers and check the other window.", source, pilot.LOCAL_TURNS, d)
                self.assertIs(p.near.get(2), other)
                self.assertFalse(source.did)
                self.assertEqual(other.did, ["Adjust"] if case == "finish normally" else [])
                if leaving:
                    self.assertIs(p.window, source)
                    self.assertIn(result["status"], ("unproven", "unverified"))
                    self.assertNotIn("Finished", result["say"])
                    self.assertFalse(result.get("proof"))
                else:
                    self.assertEqual(other.words, "Rendered layers 12/12")
                    if case == "finish normally":
                        self.assertEqual(result["status"], "done")

    def test_open_keeps_the_requested_edition(self):
        for goal, name in (("Open calculator. Plus", "Calculator"),
                           ("Launch Calculator Plus", "Calculator"),
                           ("Open Calculator Plus, sir", "Calculator"),
                           ("Open Microsoft Word XL", "Microsoft Word"),
                           ("Can you open Studio Pro?", "Studio"),
                           ("Open Browser Beta", "Browser")):
            with self.subTest(goal=goal):
                w = Stage()
                p, d = planner(w, lambda _: [dict(do="open", app=name)])
                d.has = d.titled = lambda title: title.casefold() == name.casefold()
                d.elsewhere = d.running = lambda *_: None
                d.open = Mock(return_value=w)
                self.assertEqual(p.run(goal, w, pilot.LOCAL_TURNS, d)["status"], "ask")
                d.open.assert_not_called()
        w = Stage()
        p, d = planner(w, lambda _: [dict(do="open", app="Calculator")])
        d.has = d.titled = lambda title: title.casefold() in ("calculator", "calculator plus")
        d.elsewhere = d.running = lambda *_: None
        d.open = Mock(return_value=w)
        p.run("Open calculator. Plus", w, pilot.LOCAL_TURNS, d)
        d.open.assert_called_once_with("calculator plus")

    def test_an_app_question_cannot_become_a_planner_launch(self):
        for goal in ("Did you open Calculator?", "Did you open Calculator？", "Did you open Calculator",
                     "Did you open Calculator? Open Notes.", 'Did you say "Open Calculator?"',
                     "Is Calculator open?", "Have you launched Calculator?", "How do I open Calculator？",
                     "Can you tell me if Calculator is running?", "What if I open Notes and then start Calculator?"):
            with self.subTest(goal=goal):
                w = Stage()
                p, d = planner(w, lambda _: [dict(do="open", app="Calculator", say="Opened.")])
                d.has = lambda name: False
                d.open = Mock(return_value=w)
                result = p.run(goal, w, pilot.LOCAL_TURNS, d)
                self.assertEqual(result["status"], "ask")
                d.open.assert_not_called()
        for goal in ("Open Calculator", "Can you open Calculator?", "Could you open Calculator？",
                     "Can we open Calculator?", "Did you open Notes？ Open Calculator."):
            with self.subTest(goal=goal):
                w = Stage()
                p, d = planner(w, lambda _: [dict(do="open", app="Calculator", say="Opened.")])
                d.has = lambda name: False
                d.open = Mock(return_value=w)
                p.run(goal, w, pilot.LOCAL_TURNS, d)
                d.open.assert_called_once_with("Calculator")

    def test_an_unrelated_render_count_still_allows_opening_an_app(self):
        w, other = Stage(), Stage()
        w.mark("Rendered layers 3/12")
        other.title, other.at = "Notepad", dict(pid=2, window_id=9)
        p, d = planner(w, lambda _: [dict(do="open", app="Notepad", say="Opened.")])
        d.open = Mock(return_value=other)
        p.brain.max_calls = 2
        with patch.object(pilot, "time", PageClock()):
            result = p.run("Open Notepad", w, pilot.LOCAL_TURNS, d)
        d.open.assert_called_once_with("Notepad")
        self.assertEqual(result["status"], "done")

    def test_batch_activation_keys_cannot_press_after_the_total(self):
        for key in ("enter", "space"):
            for queued in (False, True):
                with self.subTest(key=key, queued=queued):
                    w = Stage()
                    w.mark("Rendered layers 3/12")
                    w.rows[1]["focused"] = True

                    def click(row):
                        w.did.append(row["label"])
                        w.mark("Rendered layers 12/12")

                    def plan(text):
                        if len(p.brain.prompts) > 1:
                            return [dict(do="done", expect=[dict(shows="Rendered layers 12/12")])]
                        if not queued:
                            w.mark("Rendered layers 12/12")  # The app finished while the planner answered.
                        return ([dict(do="click", id=1)] if queued else []) + [dict(do="key", keys=key), dict(do="look")]

                    w.click = click
                    p, d = planner(w, plan)
                    p.brain.max_calls = 3
                    with patch.object(pilot, "time", PageClock()):
                        p.run("Render 12 layers", w, pilot.LOCAL_TURNS, d)
                    self.assertEqual(w.did, ["Adjust"] if queued else [])
                    self.assertEqual(w.words, "Rendered layers 12/12")

    def test_batch_activation_keys_can_finish_unless_stopped_on_the_final_read(self):
        for key in ("enter", "space"):
            for stop in (False, True):
                with self.subTest(key=key, stop=stop):
                    w = Stage()
                    w.mark("Rendered layers 11/12")
                    w.rows[1]["focused"] = True

                    def press(name):
                        w.did.append((name, w.words))
                        w.mark("Rendered layers 12/12")

                    def stop_on_read():
                        p.halted = True
                        return w

                    def plan(text):
                        if len(p.brain.prompts) == 1:
                            return [dict(do="key", keys=key), dict(do="look")]
                        return [dict(do="done", expect=[dict(shows="Rendered layers 12/12")])]

                    w.key = press
                    if stop:
                        # Arm Stop only after the key is ready for its last pre-dispatch read.
                        w.stir = lambda: setattr(w, "read", stop_on_read)
                    p, d = planner(w, plan)
                    p.brain.max_calls = 3
                    with patch.object(pilot, "time", PageClock()):
                        result = p.run("Render 12 layers", w, pilot.LOCAL_TURNS, d)
                    if stop:
                        self.assertTrue(p.halted)
                        self.assertEqual((result["status"], w.did, w.words), ("stopped", [], "Rendered layers 11/12"))
                    else:
                        self.assertEqual(w.did, [(key, "Rendered layers 11/12")])
                        self.assertEqual((result["status"], w.words), ("done", "Rendered layers 12/12"))
                        self.assertEqual(result["proof"], [dict(shows=w.words)])

    def test_a_finished_batch_discards_the_next_queued_click(self):
        w = Stage()
        w.mark("Rendered layer 11")

        def click(row):
            w.did.append(w.words)
            w.mark("Rendered layer 12")

        def plan(text):
            if len(p.brain.prompts) == 1:
                return "click 1\nclick 1\nlook\n"
            return [dict(do="done", expect=[dict(shows="Rendered layer 12")])]

        w.click = click
        p, d = planner(w, plan)
        p.brain.max_calls = 3
        with patch.object(pilot, "time", PageClock()):
            result = p.run("Render 12 layers", w, pilot.LOCAL_TURNS, d)
        self.assertEqual(w.did, ["Rendered layer 11"])
        self.assertEqual(w.words, "Rendered layer 12")
        self.assertIn(result["status"], ("done", "unproven", "unverified"))
        if result["status"] != "done":
            self.assertIn("12 of 12", result["say"])

    def test_a_finished_batch_discards_a_queued_menu_command(self):
        for counted in (True, False):
            with self.subTest(counted=counted):
                goal = "Render 12 layers" if counted else "Use Adjust and then choose Next Layer from the Render menu."
                w = rig.Native(dict(label="Adjust"), dict(role="Text", label="Rendered layers 11/12"),
                               title="Practice", app="practice.exe", url="")

                def read():
                    w.old = False
                    return w

                def dispatch(what, **args):
                    if what == "click":
                        w.did.append(("click", args["element_token"]))
                        w.rows[2]["label"] = "Rendered layers 12/12"
                    return dict(ok=True, ms=1, text="", data={})

                def menu(window, path, row, check):
                    w.did.append(("menu", path))
                    w.rows[2]["label"] = "Next layer selected"
                    return []  # Completed by the native menu adapter, no foreground fallback.

                def plan(text):
                    if len(p.brain.prompts) == 1:
                        return "click 1\nmenu Render > Next Layer\nlook\n"
                    return [dict(do="done", expect=[dict(shows=w.rows[2]["label"])])]

                w.read = read
                p, d = planner(w, plan)
                p.hands.call = dispatch
                p.brain.max_calls = 3
                with patch.object(pilot, "time", PageClock()), patch.object(pilot.native, "popups", return_value=[]), \
                     patch.object(pilot.native, "press", return_value=False), patch.object(pilot.knobs, "ticks", return_value={}), \
                     patch.object(pilot.knobs, "menu", side_effect=menu), patch.object(pilot.native, "keep_focus", side_effect=AssertionError):
                    result = p.run(goal, w, pilot.LOCAL_TURNS, d)
                expected = [("click", "1:1")]
                if not counted:
                    expected.append(("menu", ["Render", "Next Layer"]))
                self.assertEqual(w.did, expected, result["say"])
                self.assertEqual(w.rows[2]["label"], "Rendered layers 12/12" if counted else "Next layer selected")

    def test_a_finished_batch_discards_a_queued_point(self):
        w = Stage()
        w.mark("Rendered layers 11/12")
        icon = dict(id=3, role="Icon", label="Advance", at=(220, 40, 250, 70), box=(220, 40, 250, 70))
        w.painted, w.covers = {3: icon}, list
        w.sight = Fake(sent=1, spot=lambda *args: icon, ready=lambda window, row: (row, None),
                       press=Mock(return_value=dict(ok=True, ms=1, text="")), after=lambda *args: "here")

        def click(row):
            w.did.append(row["label"])
            w.mark("Rendered layers 12/12")

        def plan(text):
            if len(p.brain.prompts) == 1:
                return [dict(do="click", id=1), dict(do="point", id=3, target="Advance"), dict(do="look")]
            return [dict(do="done", expect=[dict(shows=w.words)])]

        w.click = click
        p, d = planner(w, plan)
        p.brain.max_calls = 3
        with patch.object(pilot, "time", PageClock()):
            p.run("Render 12 layers", w, pilot.LOCAL_TURNS, d)
        self.assertEqual((w.did, w.words), (["Adjust"], "Rendered layers 12/12"))
        w.sight.press.assert_not_called()

    def test_batch_click_rechecks_the_total_after_planning(self):
        for change in ("while planning", "on read", "unchanged"):
            with self.subTest(change=change):
                w = Stage()
                w.mark("Rendered layer 11")
                pending = False

                def read():
                    nonlocal pending
                    if pending:
                        w.mark("Rendered layer 12")
                        pending = False
                    return w

                def click(row):
                    w.did.append(w.words)
                    w.mark("Rendered layer 12")

                def plan(text):
                    nonlocal pending
                    if len(p.brain.prompts) == 1:
                        if change == "while planning":
                            w.mark("Rendered layer 12")
                        pending = change == "on read"
                        return "click 1\nlook\n"
                    return [dict(do="done", expect=[dict(shows="Rendered layer 12")])]

                w.read, w.click = read, click
                p, d = planner(w, plan)
                p.brain.max_calls = 3
                with patch.object(pilot, "time", PageClock()):
                    result = p.run("Render 12 layers", w, pilot.LOCAL_TURNS, d)
                self.assertEqual(w.did, ["Rendered layer 11"] if change == "unchanged" else [])
                self.assertEqual(w.words, "Rendered layer 12")
                if change == "unchanged":
                    self.assertEqual(result["status"], "done")

    def test_highlight_cannot_transfer_a_batch_press(self):
        for change in ("label", "disabled", "target", "counter", "partial", "stop", "same"):
            with self.subTest(change=change):
                w = Stage()
                w.mark("Rendered layer 11")
                w.click = lambda r: (w.did.append(r["label"]), w.mark("Rendered layer 12"))
                p, d = planner(w, lambda t: "click 1\nlook\n" if len(p.brain.prompts) == 1 else
                               [dict(do="done", expect=[dict(shows="Rendered layer 12")])])
                p.brain.max_calls = 3
                def highlight(row, **how):
                    if change == "label":
                        w.rows[1]["label"] = "Publish"
                    elif change == "disabled":
                        w.rows[1]["enabled"] = False
                    elif change == "target":
                        w.url = "https://practice.invalid/other"
                    elif change == "counter":
                        w.mark("Rendered layer 12")
                    elif change == "partial":
                        w.partial = True
                    elif change == "stop":
                        p.halted = True
                p.touch = highlight
                with patch.object(pilot, "time", PageClock()):
                    result = p.run("Render 12 layers", w, pilot.LOCAL_TURNS, d)
                self.assertEqual(w.did, ["Adjust"] if change == "same" else [])
                if change == "stop":
                    self.assertEqual(result["status"], "stopped")
                elif change == "same":
                    self.assertEqual(result["status"], "done")

    def test_rendering_continues_past_a_short_redraw(self):
        # 1..97, then 95, 96, 97 and on to 600.
        result, w = self.render_layers(lambda n: n if n <= 97 else n - 3, 604)
        self.assertEqual((result["status"], len(w.did), w.words), ("done", 603, "Rendered layer 600"))

    def test_stop_during_a_long_render_prevents_the_next_click(self):
        result, w = self.render_layers(lambda n: n, 162, stop_at=160)
        self.assertEqual((result["status"], len(w.did), w.words), ("stopped", 160, "Rendered layer 160"))

    def test_render_progress_belongs_to_one_window_and_batch(self):
        goal = "Render 600 layers in Scene A, then render 600 layers in Scene B."
        w, step = Stage(), dict(do="click", id=1)
        progress = horizon.Progress(w)
        calls = horizon.MOST
        for window, title in ((7, "Scene A"), (8, "Scene A"), (8, "Scene B")):
            w.at["window_id"], w.title = window, title
            # 96 was never credited, but a redraw below 97 cannot earn it.
            for first, earns in ((96, True), (95, False), (96, False), (97, True)):
                with self.subTest(window=window, title=title, layer=first + 1):
                    w.mark(f"Rendered layer {first}")
                    prior = progress.before(w, step, goal, "")
                    w.mark(f"Rendered layer {first + 1}")
                    previous = progress.limit
                    progress.extend(calls, w, [(step, prior)], goal, "")
                    self.assertEqual(progress.limit, calls + horizon.PATIENCE if earns else previous)
                    calls += 1

    def test_only_distinct_revisions_can_keep_renewing_one_field(self):
        for cycling in (True, False):
            with self.subTest(cycling=cycling), patch.object(pilot, "time", PageClock()):
                w = Stage()
                w.rows[1].update(role="Edit", label="Notes")
                def write(row, value):
                    w.did.append(value)
                    w.rows = {**w.rows, 1: dict(row, value=value)}
                w.set = write
                def plan(text):
                    n = len(w.did) + 1
                    if n > 320:
                        return [dict(do="done", expect=[dict(id=1, value="Draft revision 320")])]
                    value = f"Draft revision {n % 97 if cycling else n}"
                    return [dict(do="set", id=1, value=value), dict(do="look")]
                p, d = planner(w, plan)
                p.brain.max_calls = horizon.MOST + 1 if cycling else 321
                result = p.run("Change each label", w, pilot.LOCAL_TURNS, d)
                self.assertEqual(w.rows[1]["value"], w.did[-1])
                if cycling:
                    self.assertIn(result["status"], ("unverified", "ask"))
                    self.assertEqual(len(set(w.did)), 97)
                    self.assertGreater(len(w.did), 97)
                    self.assertLessEqual(result["calls"], horizon.MOST)
                else:
                    self.assertEqual((result["status"], len(set(w.did)), w.did[-1]), ("done", 320, "Draft revision 320"))

    def test_numbered_work_must_advance_the_requested_operation(self):
        def earns(goal, first, second, title="Practice"):
            w, step = Stage(), dict(do="click", id=1)
            w.title = title
            w.mark(first)
            progress, mode = horizon.Progress(w), horizon.watching(goal)
            prior = progress.before(w, step, goal, mode)
            w.mark(second)
            if prior:
                progress.extend(horizon.MOST, w, [(step, prior)], goal, mode)
            return progress.limit > horizon.MOST

        for verb in ("Selected", "Viewed", "Opened", "Processed"):
            self.assertFalse(earns("Open the file and render 200 layers", f"{verb} layer 150", f"{verb} layer 151"), verb)
        self.assertFalse(earns("Render 200 layers", "Selected layer 150", "Selected layer 151"))
        self.assertFalse(earns("Watch and click Adjust on each new layer until I say stop", "Selected layer 150", "Selected layer 151"))
        for goal in ("Render 200 layers", "From these 300 layers, render 200 layers", "Render the remaining 200 layers",
                     "Render 200 layers, but don't render hidden layers", "Don't render 500 layers, render 200 layers"):
            with self.subTest(goal=goal):
                self.assertTrue(earns(goal, "Rendered layer 199", "Rendered layer 200"))
                self.assertFalse(earns(goal, "Rendered layer 200", "Rendered layer 201"))
                self.assertFalse(earns(goal, "Selected layer 150", "Selected layer 151"))
        for old, new in ((200, 500), (500, 200)):
            goal = f"Render {old} layers. No, don't render {old} layers; render {new} layers instead"
            self.assertTrue(earns(goal, f"Rendered layer {new - 1}", f"Rendered layer {new}"))
            self.assertFalse(earns(goal, f"Rendered layer {new}", f"Rendered layer {new + 1}"))
        for goal in ("Render 200 layers, then don’t render 200 layers", 'Type "render 200 layers"', "Render 0 layers"):
            self.assertFalse(earns(goal, "Rendered layer 150", "Rendered layer 151"))
        self.assertTrue(earns("Render 500 layers, don't render 200 layers", "Rendered layer 200", "Rendered layer 201"))
        for mark in ('"batch"', "'batch'", "‘batch’"):
            self.assertTrue(earns(f"Render 200 layers. Do not {mark} render 200 layers", "Rendered layer 150", "Rendered layer 151"))
        batches = "Render 500 layers in Scene A, then render 100 layers in Scene B."
        self.assertTrue(earns(batches, "Rendered layer 150", "Rendered layer 151"))
        self.assertTrue(earns(batches, "Rendered layer 150", "Rendered layer 151", "Scene A – Editor"))
        self.assertFalse(earns(batches, "Rendered layer 100", "Rendered layer 101", "Editor – Scene B"))
        self.assertTrue(earns(batches, "Rendered layer 99", "Rendered layer 100", "Scene B"))
        for first, second in (("Draft", "Draft Copy"), ('"Draft"', '"Draft Copy"'), ("‘Draft’", "‘Draft Copy’"),
                              ("“Draft”", "“Draft Copy”"), ("Draft", "`Draft Copy`")):
            named = f"Render 100 layers in {first}, then render 500 layers in {second}."
            self.assertTrue(earns(named, "Rendered layer 150", "Rendered layer 151", "Draft Copy – Editor"))
            self.assertFalse(earns(named, "Rendered layer 150", "Rendered layer 151", "Editor – Draft"))
            self.assertFalse(earns(named, "Rendered layer 150", "Rendered layer 151", "Draft Copycat"))
        named = 'Render 100 layers in "A, then render 600 layers", then render 500 layers in "B and C".'
        self.assertTrue(earns(named, "Rendered layer 150", "Rendered layer 151", "B and C"))
        self.assertFalse(earns(named, "Rendered layer 150", "Rendered layer 151", "A, then render 600 layers"))
        self.assertFalse(earns(named, "Rendered layer 150 of 600", "Rendered layer 151 of 600"))
        for name in ("“Client’s Draft Copy”", "‘Client’s Draft Copy’", "'Client's Draft Copy'"):
            named = f"Render 100 layers in Draft Copy, then render 500 layers in {name}"
            for title in ("Client’s Draft Copy", "Client's Draft Copy", "Client’s  Draft Copy – Editor"):
                self.assertTrue(earns(named, "Rendered layer 150", "Rendered layer 151", title))
            self.assertFalse(earns(named, "Rendered layer 150", "Rendered layer 151", "Draft Copy"))
        for name in ("Draft  Copy", "DRAFT COPY", "Draft\tCopy"):
            named = f'Render 100 layers in "Draft Copy", then render 500 layers in "{name}"'
            self.assertTrue(earns(named, "Rendered layer 150", "Rendered layer 151", name))
            self.assertFalse(earns(named, "Rendered layer 150", "Rendered layer 151", "Draft Copy"))
        for label, title in (("Straße", "STRASSE"), ("Scene\nB", "Scene B"), ("Cafe\u0301", "Café")):
            named = f"Render 100 layers in Draft, then render 500 layers in {label}"
            self.assertTrue(earns(named, "Rendered layer 150", "Rendered layer 151", title))
            self.assertFalse(earns(named + f", then don't render 500 layers in {title}", "Rendered layer 150", "Rendered layer 151", title))
        cancelled = """Render 500 layers in “Client’s Draft”, then don't render 500 layers in "Client's Draft"."""
        self.assertFalse(earns(cancelled, "Rendered layer 150", "Rendered layer 151", "Client’s Draft"))
        for name in ("Scene A", '"Scene A"', '"Scene\nA"', "Scene\nA"):
            cancelled = f"Render 500 layers in Scene A, then don't render 500 layers in {name}\nSave the project"
            self.assertFalse(earns(cancelled, "Rendered layer 150", "Rendered layer 151", "Scene A"))
            self.assertFalse(earns(cancelled, "Rendered layer 150", "Rendered layer 151"))
            elsewhere = cancelled + "\nRender 200 layers in Scene B."
            self.assertFalse(earns(elsewhere, "Rendered layer 150", "Rendered layer 151", "Scene A"))
            self.assertTrue(earns(elsewhere, "Rendered layer 150", "Rendered layer 151", "Scene B"))
            self.assertTrue(earns(elsewhere + " Render 300 layers in Scene A.", "Rendered layer 150", "Rendered layer 151", "Scene A"))
        wrapped = "Render 500 layers in Scene\nA"
        self.assertFalse(earns(wrapped + ", then don't render 500 layers in Scene A", "Rendered layer 150", "Rendered layer 151", "Editor"))
        # A cancellation names an existing job. Never guess every verb
        # the user could put on the next line to decide where that name ends.
        for name in ("Scene A", "Scene\nA", '"Scene\nA"'):
            for more in ("Export the project", "Zoom out", "Deselect all", "Frobnicate"):
                stopped = f"Render 500 layers in Scene A\nDon't render 500 layers in {name}\n{more}"
                self.assertFalse(earns(stopped, "Rendered layer 150", "Rendered layer 151", "Editor"))
        overlap_names = "Render 100 layers in Scene A. Render 100 layers in Scene.\nDon't render 100 layers in Scene\nA\nExport the project"
        self.assertTrue(earns(overlap_names, "Rendered layer 98", "Rendered layer 99", "Scene"))
        self.assertFalse(earns(overlap_names, "Rendered layer 98", "Rendered layer 99", "Scene A"))
        same = wrapped + "\nRender 500 layers in Scene\nDon't render 500 layers in Scene"
        self.assertTrue(earns(same, "Rendered layer 150", "Rendered layer 151", "Editor"))
        overlap = "Render 500 layers in Draft Copy, then render 200 layers in Draft. Don't render 500 layers in Draft Copy."
        for title in ("Draft Copy — Editor — Draft", "Draft — Editor — Draft Copy"):
            self.assertTrue(earns(overlap, "Rendered layer 150 of 200", "Rendered layer 151 of 200", title))
        self.assertFalse(earns(overlap, "Rendered layer 150 of 200", "Rendered layer 151 of 200", "Draft Copy — Editor"))
        self.assertFalse(earns(overlap, "Rendered layer 150", "Rendered layer 151", "Draft Copy — Editor"))
        mismatch = "Render 500 layers in Scene, then render 200 layers in Scene B.\nDon't render 500 layers in Scene\nB."
        self.assertTrue(earns(mismatch, "Rendered layer 150", "Rendered layer 151", "Scene"))
        self.assertTrue(earns(mismatch, "Rendered layer 150", "Rendered layer 151", "Scene B"))
        self.assertFalse(earns(mismatch, "Rendered layer 200", "Rendered layer 201", "Scene B"))
        for verb in ("Review", "Save", "Open", "Check", "Edit"):
            named = f"Render 500 layers in Client\n{verb}, then don't render 500 layers in Client {verb}"
            self.assertFalse(earns(named, "Rendered layer 150", "Rendered layer 151", f"Client {verb}"))
            for short in ('"Draft"', "'Draft'", "“Draft”", "‘Draft’", "`Draft`"):
                stopped = f'Render 500 layers in Draft and render 200 layers in "Draft {verb}".\nDon’t render 500 layers in {short}\n{verb}.'
                self.assertFalse(earns(stopped, "Rendered layer 150", "Rendered layer 151", "Draft"))
                self.assertTrue(earns(stopped, "Rendered layer 150", "Rendered layer 151", f"Draft {verb}"))
        # A new job may extend an earlier title by any number of lines.
        for length in range(1, 5):
            words = "North Wing Annex Level Three".split()[:length + 1]
            short, long = " ".join(words[:-1]), " ".join(words)
            small = f"Render 100 layers in {short}"
            large = "Render 500 layers in " + "\n".join(words)
            for goal in (small + ". " + large, large + ". " + small):
                self.assertTrue(earns(goal, "Rendered layer 150", "Rendered layer 151", long))
                self.assertFalse(earns(goal, "Rendered layer 150", "Rendered layer 151", short))
        # The first request may itself be followed by an unfamiliar
        # instruction. A cancellation still applies at a line boundary.
        for newline in ("\n", "\r\n"):
            for command in ("Export the project", "Zoom out", "Frobnicate"):
                lines = ["Render 500 layers in North", "Wing", command + "."]
                for name in ("North Wing", "North" + newline + "Wing", '"North Wing"'):
                    goal = newline.join(lines + [f"Don't render 500 layers in {name}."])
                    for title in ("North Wing", "Practice"):
                        self.assertFalse(earns(goal, "Rendered layer 150", "Rendered layer 151", title), goal)
                    other = goal + " Render 300 layers in South Wing."
                    self.assertFalse(earns(other, "Rendered layer 150", "Rendered layer 151", "North Wing"))
                    self.assertTrue(earns(other, "Rendered layer 150", "Rendered layer 151", "South Wing"))
        for name in ('"North\nWing\nAnnex"', "North\nWing\nAnnex"):
            longer = f"Render 500 layers in {name}. Don't render 500 layers in North Wing."
            self.assertTrue(earns(longer, "Rendered layer 150", "Rendered layer 151", "North Wing Annex"))
        for project in ("North\nWing", "North\nWing\nAnnex"):
            for other in ("North\nEast", "North\nWarehouse", "North\nAnnex"):
                goal = f"Render 500 layers in {project}. Don't render 500 layers in {other}."
                self.assertTrue(earns(goal, "Rendered layer 150", "Rendered layer 151", "Editor"), goal)
        atomic = 'Render 500 layers in "North\nWing\nAnnex". Don’t render 500 layers in North Wing.'
        self.assertTrue(earns(atomic, "Rendered layer 150", "Rendered layer 151", "Editor"))
        # Neither command has to be in a fixed verb list. The complete
        # shared name ends at a line boundary in both clauses.
        for left, right in (("Export the project", "Zoom out"), ("Foo", "Bar")):
            for wrapped_name in ("North Wing", "North\nWing", "North\r\nWing"):
                goal = f"Render 500 layers in North\nWing\n{left}.\nDon't render 500 layers in {wrapped_name}\n{right}."
                for title in ("Editor", "North Wing"):
                    self.assertFalse(earns(goal, "Rendered layer 150", "Rendered layer 151", title), goal)
                self.assertTrue(earns(goal + "\nRender 300 layers in South.", "Rendered layer 150", "Rendered layer 151", "South"))
                self.assertFalse(earns(goal + "\nRender 300 layers in South.", "Rendered layer 150", "Rendered layer 151", "North Wing"))
        for sep in ("\n", "\r\n", "\u2028", "\u2029", "\x85"):
            goal = f'Render 500 layers in "North Wing{sep}Annex". Don’t render 500 layers in "North Wing".'
            self.assertTrue(earns(goal, "Rendered layer 150", "Rendered layer 151", "Editor"), goal)
        later = "Render 100 layers, then render 500 layers"
        self.assertFalse(earns(later, "Rendered layer 100", "Rendered layer 101"))
        self.assertTrue(earns(later, "Rendered layer 100 of 500", "Rendered layer 101 of 500"))
        self.assertFalse(earns("Render 500 layers. No, render 100 layers instead", "Rendered layer 100", "Rendered layer 101"))
        each = "Watch and click Adjust for each of the new layers until I say stop"
        self.assertTrue(earns(each, "Rendered layer 150", "Rendered layer 151"))
        self.assertFalse(earns(each, "Viewed layer 150", "Viewed layer 151"))
        self.assertFalse(earns(each, "Rendered frame 150", "Rendered frame 151"))
        self.assertFalse(earns("Do not render 200 layers", "Rendered layer 150", "Rendered layer 151"))
        self.assertFalse(earns("Keep working to render 1,20 layers until I say stop", "Rendered layer 10", "Rendered layer 11"))
        self.assertTrue(earns("Save all 200 files", "Saved file 150", "Saved file 151"))
        self.assertTrue(earns("Copy the next 200 rows", "Copied row 150", "Copied row 151"))
        for total in ("1000", "1,000"):
            goal = f"Process {total} rows"
            self.assertTrue(earns(goal, "Processed row 150", "Processed row 151"))
            self.assertTrue(earns(goal, "Processed row 999 of 1,000", "Processed row 1,000 of 1,000"))
            self.assertFalse(earns(goal, "Processed row 1,000", "Processed row 1,001"))
            self.assertFalse(earns(goal, "Processed row 999", "Processed row 1,00"))
        self.assertFalse(earns("Process 1,20 rows", "Processed row 10", "Processed row 11"))
        self.assertFalse(earns("Process 1000 rows", "Processed row 150 of 150", "Processed row 151 of 150"))

    def test_only_the_recorded_action_in_the_same_field_earns_more_turns(self):
        w = Stage()
        w.rows[1].update(role="Edit", label="Notes", focused=True, value="old")
        step = dict(do="type", text="new")
        progress = horizon.Progress(w)
        prior = progress.before(w, step, WORK, "")
        w.rows[1]["value"] = "new"
        extend = lambda action: progress.extend(horizon.MOST, w, [(action, prior)], WORK, "")
        extend(dict(do="click", id=1))
        extend(dict(do="type"))
        w.rows[1]["focused"] = False
        extend(step)
        w.rows[1]["focused"] = True
        old = w.url
        w.url = "https://practice.invalid/elsewhere"
        extend(step)
        self.assertEqual(progress.limit, horizon.MOST)
        w.url = old
        extend(step)
        self.assertEqual(progress.limit, horizon.MOST + horizon.PATIENCE)
        w.rows[1]["is_password"] = True
        self.assertIsNone(progress.before(w, step, WORK, ""))

    def append_run(self, goal, edits, typing=False, label="Caption"):
        # Keep the original field snapshots intact for the final checks.
        w = rig.Page(*(dict(role="Edit", label=f"{label} {i}", value="Draft", focused=i == 1)
                       for i in range(1, max(i for i, _ in edits) + 1)), url="https://practice.invalid/notes")
        def write(row, value):
            w.did.append((row["id"], value))
            w.rows = {**w.rows, row["id"]: dict(row, value=value)}
        w.set = write
        w.write = lambda text, lines: w.add(w.cursor(), text)
        wanted = {i: "Draft" for i in w.rows}
        for i, text in edits:
            wanted[i] += text
        def plan(prompt):
            n = len(p.brain.prompts) - 1
            if n < len(edits):
                i, text = edits[n]
                use_type = n % 2 if typing == "both" else typing
                step = dict(do="type", text=text) if use_type else dict(do="set", id=i, value=text, add=True)
                return [step, dict(do="look")]
            return [dict(do="done", expect=[dict(id=i, value=value) for i, value in wanted.items()])]
        p, d = planner(w, plan)
        p.brain.max_calls = len(edits) + 1
        with patch.object(horizon, "MOST", 12):
            result = p.run(goal, w, pilot.LOCAL_TURNS, d)
        return result, w, wanted

    def test_repeated_appends_do_not_renew_the_limit_with_a_growing_field(self):
        for typing, cycle in ((False, [" Intro"]), (False, [" Intro", " End"]), (True, [" Intro"]), ("both", [" Intro", " Outro"])):
            with self.subTest(typing=typing, cycle=cycle):
                edits = [(1, cycle[n % len(cycle)]) for n in range(15)]
                r, w, _ = self.append_run("Add the caption to my notes.", edits, typing)
                self.assertLessEqual(r["calls"], 12)
                self.assertIn(r["status"], ("ask", "unverified"))
                self.assertNotIn("proof", r)
                self.assertGreaterEqual(len(w.did), len(cycle))
                self.assertEqual(w.rows[1]["value"], "Draft" + "".join(t for _, t in edits[:len(w.did)]))

    def test_distinct_appends_or_targets_can_cross_the_limit(self):
        lines = [(1, f" Line {i}.") for i in range(1, 16)]
        fields = [(i, " edited") for i in range(1, 16)]
        for typing, edits in ((False, lines), (True, lines), (False, fields)):
            with self.subTest(typing=typing, fields=edits is fields):
                goal = "Append edited to every caption" if edits is fields else "Append each line to my notes"
                r, w, wanted = self.append_run(goal, edits, typing)
                self.assertEqual((r["status"], r["calls"], len(w.did)), ("done", 16, 15), r["say"])
                self.assertEqual({i: row["value"] for i, row in w.rows.items()}, wanted)

    def test_once_follows_an_invoice_after_sort(self):
        def rows(a, b):
            return rig.Native(*(r for i, n in ((1, a), (3, b)) for r in (
                dict(role="ListItem", label=f"Invoice {n}", element_index=i),
                dict(role="Edit", label="Note", value="Draft", parent_index=i,
                     element_index=i + 1, automation_id=f"note{n}"))),
                title="Invoices", app="practice.exe", url="")

        for retry, other in ((4, "Draft"), (2, "Draft OK")):
            with self.subTest(retry=retry):
                w = rows(1001, 1002)
                w.tree = ""

                def plan(_):
                    n = len(p.brain.prompts)
                    if n == 1:
                        w.rows = rows(1002, 1001).rows
                    if n > 2:
                        return [dict(do="ask", say="What next?")]
                    return [dict(do="set", id=2 if n == 1 else retry, value="OK", add=True), dict(do="look")]

                p, d = planner(w, plan)
                result = p.run("Append OK to each invoice note once.", w, pilot.LOCAL_TURNS, d)
                self.assertEqual((w.rows[4]["value"], w.rows[2]["value"]), ("Draft OK", other), result)
                self.assertEqual(len(result["steps"]), 1 if retry == 4 else 2)

    def test_queued_duplicate_does_not_append_twice(self):
        w = rig.Page(dict(role="Edit", label="Caption", value="Draft", focused=True), url="https://practice.invalid/notes")
        def write(row, value):
            w.did.append(value)
            w.rows = {1: dict(row, value=value)}
        w.set = write
        w.write = lambda text, lines: w.add(w.cursor(), text)
        def plan(prompt):
            if len(p.brain.prompts) == 1:
                return [dict(do="set", id=1, value=" Intro", add=True), dict(do="type", text=" Intro"), dict(do="look")]
            return [dict(do="done", expect=[dict(id=1, value="Draft Intro")])]
        p, d = planner(w, plan)
        result = p.run("Add the caption once.", w, pilot.LOCAL_TURNS, d)
        self.assertEqual(w.did, ["Draft Intro"])
        self.assertIn(result["status"], ("ask", "done"))

    def test_one_append_does_not_land_twice(self):
        for typing in (False, True, "both"):
            r, w, _ = self.append_run("Add the caption to my notes once.", [(1, " Intro")] * 4, typing)
            self.assertEqual(w.rows[1]["value"], "Draft Intro")
            self.assertEqual(len(w.did), 1)
            self.assertEqual(r["status"], "ask")
            self.assertNotIn("proof", r)

    def test_once_before_or_after_the_destination(self):
        for goal in ("Append Intro once to Caption 1.", "Type Intro in Caption 1 once, please!",
                     'Please insert "Intro" once into Caption 1, please.'):
            with self.subTest(goal=goal):
                r, w, _ = self.append_run(goal, [(1, " Intro")] * 3, "both")
                self.assertEqual((r["status"], len(w.did), w.rows[1]["value"]), ("ask", 1, "Draft Intro"))
        r, w, _ = self.append_run('Append "once" to Caption 1 twice.', [(1, " once")] * 2)
        self.assertEqual((r["status"], w.rows[1]["value"]), ("done", "Draft once once"))

    def test_a_partial_proof_cannot_complete_two_counted_destinations(self):
        goal = "Append Ada once to Row 1 and twice to Row 2."
        for edits in ([(1, " Ada"), (2, " Ada")], [(2, " Ada"), (2, " Ada")]):
            with self.subTest(edits=edits):
                r, w, _ = self.append_run(goal, edits, label="Row")
                self.assertNotEqual(r["status"], "done", r)
                self.assertNotIn("proof", r)
                self.assertEqual(len(w.did), 2)

    def test_an_explicit_repeat_belongs_only_to_its_own_row(self):
        edits = [(1, " Ada"), (1, " Ada"), (2, " Ada")]
        for goal in ("Append Ada to row 1 twice and to row 2 once.",
                     'Append "Ada" to row 2 once and to row 1 twice.',
                     "Append Ada twice to row 1 and once to row 2, please.",
                     "Append Ada once to row 2 and to row 1 twice."):
            for extra in ([], [(1, " Ada")], [(2, " Ada")]):
                with self.subTest(goal=goal, extra=extra):
                    r, w, _ = self.append_run(goal, edits + extra, label="Row")
                    self.assertEqual((w.rows[1]["value"], w.rows[2]["value"]), ("Draft Ada Ada", "Draft Ada"))
                    self.assertEqual(len(w.did), 3)
                    self.assertEqual(r["status"], "ask" if extra else "done", r["say"])

    def native_notes(self, *labels):
        w = rig.Native(*(dict(role="Edit", label=name, value="Draft", element_index=i)
                         for i, name in enumerate(labels, 1)), title="Editor", app="practice.exe", url="")
        w.children = []
        for i, row in w.rows.items():
            left, top, right, bottom = row["at"]
            row["frame"] = dict(x=left, y=top, w=right - left, h=bottom - top)
            w.children.append((100 + i, "EDIT" if i == 1 else "RICHEDIT50W", row["at"]))
        def visible(hwnd):
            self.assertEqual(hwnd, w.at["window_id"])
            return list(w.children)
        self.enterContext(patch.object(rig.native, "parts", side_effect=visible))
        return w, horizon.Progress(w)

    def try_append(self, w, progress, goal, i, text):
        step = dict(do="set", id=i, add=True, value=text)
        before = progress.before(w, step, goal, "")
        self.assertIsNotNone(before)
        if progress.already_inserted(goal, step, before, []):
            return False
        row = w.rows[i]
        w.set(row, horizon.append_text(row["value"], text))
        progress.repeated_insertions(w, [(step, before)])
        return True

    def test_repeat_counts_belong_to_named_fields(self):
        for goal in ("Append Ada once to Summary and twice to Notes.",
                     "Append Ada twice to Notes and once to Summary.",
                     "Append Ada to Summary once and to Notes twice.",
                     "Append Ada to Notes twice and to Summary once."):
            with self.subTest(goal=goal):
                w, progress = self.native_notes("Summary", "Notes")
                for i in (1, 2, 2):
                    self.assertTrue(self.try_append(w, progress, goal, i, "Ada"))
                for i in (1, 2):
                    self.assertFalse(self.try_append(w, progress, goal, i, "Ada"))
                self.assertEqual([r["value"] for r in w.body], ["Draft Ada", "Draft Ada Ada"])

    def test_counted_append_keeps_its_key_when_the_field_fills(self):
        for old in ("", "Draft "):
            for count, word in ((1, "once"), (2, "twice")):
                with self.subTest(old=old, count=count):
                    w, progress = self.native_notes("Summary")
                    w.rows[1]["value"] = old
                    goal = f"Append Ada to Summary {word}."
                    for _ in range(count):
                        self.assertTrue(self.try_append(w, progress, goal, 1, " Ada"))
                    self.assertFalse(self.try_append(w, progress, goal, 1, " Ada"))
                    self.assertFalse(self.try_append(w, progress, goal, 1, "Ada"))
                    self.assertEqual(w.rows[1]["value"], old + " Ada" * count)
                    self.assertTrue(progress.verified_edits(w))

    def test_field_as_description_or_part_of_a_label(self):
        goal = "Append Ada to the Summary field once."
        w, progress = self.native_notes("Summary", "Notes")
        self.assertFalse(self.try_append(w, progress, goal, 2, "Ada"))
        self.assertTrue(self.try_append(w, progress, goal, 1, "Ada"))
        self.assertFalse(self.try_append(w, progress, goal, 1, "Ada"))
        self.assertTrue(progress.verified_edits(w))
        self.assertEqual([r["value"] for r in w.body], ["Draft Ada", "Draft"])

        w, progress = self.native_notes("Summary", "Summary field")
        self.assertFalse(self.try_append(w, progress, goal, 1, "Ada"))
        self.assertTrue(self.try_append(w, progress, goal, 2, "Ada"))
        self.assertTrue(progress.verified_edits(w))
        self.assertEqual([r["value"] for r in w.body], ["Draft", "Draft Ada"])

    def test_each_visible_native_notes_field_gets_one_append(self):
        goal = "Append OK to each Notes field once."
        w, progress = self.native_notes("Notes", "Notes")
        self.assertNotEqual(w.rows[1]["at"], w.rows[2]["at"])
        for i in (1, 2):
            self.assertTrue(self.try_append(w, progress, goal, i, "OK"))
        for i in (2, 1):
            self.assertFalse(self.try_append(w, progress, goal, i, "OK"))
        self.assertEqual([r["value"] for r in w.body], ["Draft OK", "Draft OK"])

    def test_renumbered_duplicate_notes_does_not_get_another_append(self):
        goal = "Append OK to each Notes field once."
        w, progress = self.native_notes("Notes", "Notes")
        self.assertTrue(self.try_append(w, progress, goal, 1, "OK"))
        # A status line appears and the second edit leaves the viewport.
        # The first edit now occupies the former second edit's number and bounds.
        w.children = [(101, "EDIT", w.rows[2]["at"])]
        w.rows = {1: dict(id=1, element_index=1, role="Text", label="Changes pending"),
                  2: dict(w.rows[1], id=2, element_index=2, at=w.rows[2]["at"], frame=w.rows[2]["frame"])}
        self.assertFalse(self.try_append(w, progress, goal, 2, "OK"))
        self.assertEqual(w.rows[2]["value"], "Draft OK")

    def test_native_notes_require_the_same_distinct_children_for_another_append(self):
        goal = "Append OK to each Notes field once."
        for change in ("missing", "overlap", "swapped", "replaced"):
            with self.subTest(change=change):
                w, progress = self.native_notes("Notes", "Notes")
                self.assertTrue(self.try_append(w, progress, goal, 1, "OK"))
                first, second = w.children
                replacement = (103, second[1], second[2])
                if change == "missing":
                    w.children = []
                elif change == "overlap":
                    w.children.append(replacement)
                elif change == "swapped":
                    w.children = [(second[0], second[1], first[2]), (first[0], first[1], second[2])]
                else:
                    w.children = [first, replacement]
                self.assertFalse(self.try_append(w, progress, goal, 2, "OK"))
                self.assertEqual([r["value"] for r in w.body], ["Draft OK", "Draft"])

    def append_readback(self, w, observed):
        goal = "Append Ada to Summary once."
        p = horizon.Progress(w)
        step = dict(do="set", id=1, add=True, value="Ada")
        prior = p.before(w, step, goal, "")
        self.assertFalse(p.already_inserted(goal, step, prior, []))
        w.set(w.rows[1], observed)
        p.repeated_insertions(w, [(step, prior)])
        p.extend(horizon.MOST, w, [(step, prior)], goal, "")
        return p, goal

    def test_native_append_counts_the_separator_but_not_a_retry(self):
        w = rig.Native(dict(role="Edit", label="Summary", value="Draft", focused=True,
                            element_index=1, automation_id="summary"), url="", app="practice.exe")
        p, goal = self.append_readback(w, "Draft Ada")
        self.assertEqual((len(p.insertions), len(p.receipts), p.limit), (1, 1, horizon.MOST + horizon.PATIENCE))
        for retry in (dict(do="set", id=1, add=True, value=" Ada"), dict(do="type", text=" Ada")):
            with self.subTest(retry=retry):
                self.assertTrue(p.already_inserted(goal, retry, p.before(w, retry, goal, ""), []))

    def test_native_append_requires_the_original_prefix(self):
        for observed in ("Ada", "Other Ada"):
            with self.subTest(observed=observed):
                w = rig.Native(dict(role="Edit", label="Summary", value="Draft", focused=True,
                                    element_index=1, automation_id="summary"), url="", app="practice.exe")
                p, _ = self.append_readback(w, observed)
                self.assertEqual((len(p.insertions), len(p.receipts), p.limit), (0, 0, horizon.MOST))

    def test_browser_append_accepts_a_multiline_separator(self):
        w = rig.Page(dict(role="Edit", label="Summary", value="Draft", focused=True,
                          el=Fake(CurrentAriaProperties="multiline=true")))
        w.lines = lambda row: True
        p, _ = self.append_readback(w, "Draft\nAda")
        self.assertEqual((len(p.insertions), len(p.receipts), p.limit), (1, 1, horizon.MOST + horizon.PATIENCE))

    def test_browser_separator_retry_respects_deliberate_whitespace(self):
        goal = "Append Ada to Summary once."
        w = rig.Page(dict(role="Edit", label="Summary", value="Draft", focused=True,
                          el=Fake(CurrentAriaProperties="multiline=true")))
        # Use Page.add's real whole-field path, without a browser or a keyboard.
        w.was_stop, w.quit = None, lambda: 0
        w.fox, w.apart, w.mixed = True, lambda: True, lambda row: False
        w.exact = w.all_of = w.value_of
        w.waits = lambda row, text: False
        w.lines = lambda row: rig.page.Page.lines(w, row)
        p = horizon.Progress(w)
        step = dict(do="set", id=1, value="Ada", add=True)
        before = p.before(w, step, goal, "")
        self.assertFalse(p.already_inserted(goal, step, before, []))
        rig.page.Page.add(w, w.rows[1], step["value"])
        self.assertEqual(w.rows[1]["value"], "Draft\nAda")
        p.repeated_insertions(w, [(step, before)])
        for text in ("\nAda", "\n\nAda", "\n Ada", "  Ada", "Ada\n", "Ada "):
            with self.subTest(text=text):
                retry = dict(do="type", text=text)
                self.assertEqual(p.already_inserted(goal, retry, p.before(w, retry, goal, ""), []), text == "\nAda")

    def test_tab_identity_loss_never_permits_a_one_time_append(self):
        goal = "Append Ada to Summary once."
        step = dict(do="set", id=1, value="Ada", add=True)
        for first, second, block in ((8, None, True), (None, 8, True), (8, 9, False), (8, 8, True)):
            with self.subTest(first=first, second=second):
                w = rig.Page(dict(role="Edit", label="Summary", value="Draft"))
                p = horizon.Progress(w)
                w.tabs = [dict(id=first, selected=True)] if first else []
                prior = p.before(w, step, goal, "")
                self.assertFalse(p.already_inserted(goal, step, prior, []))
                w.rows[1]["value"] = "Draft Ada"
                p.repeated_insertions(w, [(step, prior)])
                w.tabs = [dict(id=second, selected=True)] if second else []
                w.title = "Editor — saved"
                # Two distinct tabs are different insertion keys. Naming a single
                # field once still prohibits a second dispatch on either tab.
                at = p.before(w, step, goal, "")
                self.assertTrue(p.already_inserted(goal, step, at, []))
                self.assertEqual(p.already_inserted("Append Ada once.", step, at, []), block)
                if not block:
                    self.assertFalse(p.verified_edits(w))  # only the second tab is visible

    def test_once_added_during_planning_keeps_the_git_bash_confirmation(self):
        for allow in (True, False):
            with self.subTest(allow=allow):
                w = rig.Native(dict(role="Text", label="$"), app="mintty.exe", title="Git Bash", url="")
                w.heard, w.look, w.ocr = w.did.append, w.read, "me@pc ~/work (main)\n$"
                w.busy = lambda: False
                def plan(_):
                    if not w.did and len(p.brain.prompts) <= 2:
                        return [dict(do="type", text="git status\n")]
                    return [dict(do="ask", say="What next?")]
                p, d = planner(w, plan)
                p.approve = Mock(return_value=allow)
                final = lambda *_: ("Run git status once", True)
                shell = dict(who=["bash"], raw=True, mute=False, why="")
                with patch.object(pilot.native, "kind", return_value="mintty"), \
                        patch.object(pilot.terminal, "inside", return_value=shell), \
                        patch.object(pilot.terminal, "at_work", return_value=False):
                    result = p.run("Run git status", w, pilot.LOCAL_TURNS, d, head=final)
                self.assertEqual(p.approve.call_count, 1, result["say"])
                self.assertIn("git status", p.approve.call_args.args[0])
                self.assertEqual(w.did, ["git status\n"] if allow else [], result["say"])

    def test_count_supplied_after_planning_uses_the_field_after_tab(self):
        final = "Type OK once in each field."
        for source in ("head", "second", "late"):
            with self.subTest(source=source):
                w = rig.Page(dict(role="Edit", label="First", focused=True), dict(role="Edit", label="Second"))
                def key(name):
                    self.assertEqual(name.lower(), "tab")
                    w.advance = True                 # the old snapshot still points at First
                def read():
                    if getattr(w, "advance", False):
                        w.rows[1]["focused"], w.rows[2]["focused"] = False, True
                    return w
                def write(text, *args):
                    row = w.cursor()
                    w.did.append(row["label"])
                    row["value"] += text
                w.key, w.read, w.write = key, read, write
                def plan(_):
                    enter = dict(do="type", text="OK")
                    if len(p.brain.prompts) > 3:
                        return [dict(do="ask", say="No more actions.")]
                    return [dict(enter), dict(do="key", keys="Tab"), dict(enter), dict(enter)]
                p, d = planner(w, plan)
                reply = lambda *_: (final, True)
                args = {source: reply if source == "head" else Mock(side_effect=[final] + [None] * 12)}
                result = p.run("Type OK", w, pilot.LOCAL_TURNS, d, **args)
                self.assertEqual(w.did, ["First", "Second"], result["say"])
                self.assertEqual([row["value"] for row in w.body], ["OK", "OK"])
                self.assertEqual(result["status"], "ask")
                self.assertIn("Which window and field", result["say"])

    def test_counted_stream_waits_for_the_add_flag(self):
        w = rig.Page(dict(role="Edit", label="Summary", value="Draft", focused=True))
        payload = " Add this sentence and keep all the original text in the field." * 2
        class Streaming(Script):
            def ask(self, text, on_text=None, picture=None):
                self.prompts.append(text)
                if len(self.prompts) > 2:
                    raise AssertionError("The repeated edit should already have been stopped.")
                line = json.dumps(dict(do="set", id=1, value=payload, add=True)) + '\n{"do":"look"}\n'
                split = line.index(payload) + 70
                on_text(line[:split])
                on_text(line[split:])
                return dict(final=line, text=line, first=1, total=1)
        p, d = planner(w, None)
        p.brain = Streaming(None)
        result = p.run("Append this passage to Summary once.", w, pilot.LOCAL_TURNS, d)
        self.assertEqual(w.rows[1]["value"], "Draft" + payload)
        self.assertEqual(result["status"], "ask", result["say"])
        self.assertEqual(len(p.brain.prompts), 2)

    def test_native_append_keeps_requested_spacing(self):
        for words, want in (("Ada", "Draft Ada"), (" Ada", "Draft Ada"), ("\nAda", "Draft\nAda"),
                            (", Ada", "Draft, Ada"), ("  Ada", "Draft  Ada"), ("", "Draft")):
            self.assertEqual(horizon.append_text("Draft", words), want)
        self.assertEqual(horizon.append_text("Draft\n", "Ada"), "Draft\nAda")

    def test_renumbering_a_native_edit_does_not_renew_once(self):
        goal = "Append OK to Résumé once."
        for identity in (dict(automation_id="docSummary"), {}):
            with self.subTest(identity=identity):
                w = rig.Native(dict(role="Edit", label="Résumé", element_index=1, value="Draft ", **identity),
                               title="Editor", app="practice.exe", url="")
                progress = horizon.Progress(w)
                step = dict(do="set", id=1, add=True, value="OK")
                prior = progress.before(w, step, goal, "")
                self.assertFalse(progress.already_inserted(goal, step, prior, []))
                w.set(w.rows[1], "Draft OK")
                progress.repeated_insertions(w, [(step, prior)])
                self.assertTrue(progress.insertions)
                # A status line appeared above the same edit on the next UIA read.
                w.rows = {1: dict(id=1, element_index=1, role="Text", label="Changes pending"),
                          2: dict(w.rows[1], id=2, element_index=2)}
                retry = dict(step, id=2)
                self.assertTrue(progress.already_inserted(goal, retry, progress.before(w, retry, goal, ""), []))

    def test_two_native_edits_can_share_a_label_and_reuse_a_number(self):
        goal = "Append OK to each Résumé once."
        w = rig.Native(*(dict(role="Edit", label="Résumé", value="Draft ", element_index=i, automation_id=key)
                         for i, key in enumerate(("firstSummary", "secondSummary"), 1)),
                       title="Editor", app="practice.exe", url="")
        progress = horizon.Progress(w)
        step = dict(do="set", id=1, add=True, value="OK")
        prior = progress.before(w, step, goal, "")
        self.assertFalse(progress.already_inserted(goal, step, prior, []))
        w.set(w.rows[1], "Draft OK")
        progress.repeated_insertions(w, [(step, prior)])
        # Scroll past the first field. The second takes its number.
        w.rows = {1: dict(w.rows[2], id=1, element_index=1)}
        self.assertFalse(progress.already_inserted(goal, step, progress.before(w, step, goal, ""), []))

    def test_changing_native_identity_never_supplies_a_new_allowance(self):
        goal = "Append OK to Résumé once."
        for initial, later in (("summary", ""), ("", "summary")):
            with self.subTest(initial=initial):
                w = rig.Native(dict(role="Edit", label="Résumé", value="Draft ", element_index=1, automation_id=initial))
                p = horizon.Progress(w)
                step = dict(do="set", id=1, add=True, value="OK")
                prior = p.before(w, step, goal, "")
                self.assertFalse(p.already_inserted(goal, step, prior, []))
                w.rows = {2: dict(w.rows[1], id=2, element_index=2, value="Draft OK", automation_id=later)}
                p.repeated_insertions(w, [(step, prior)])
                self.assertFalse(p.insertions)
                retry = dict(step, id=2)
                self.assertTrue(p.already_inserted(goal, retry, p.before(w, retry, goal, ""), []))

    def test_a_renumbered_control_can_earn_one_receipt_but_a_duplicate_cannot(self):
        goal = "Append OK to Résumé twice."
        for duplicate in (False, True):
            with self.subTest(duplicate=duplicate):
                w = rig.Native(dict(role="Edit", label="Résumé", value="Draft ", element_index=1, automation_id="summary"))
                p = horizon.Progress(w)
                step = dict(do="set", id=1, add=True, value="OK")
                prior = p.before(w, step, goal, "")
                self.assertFalse(p.already_inserted(goal, step, prior, []))
                old = w.rows[1]
                w.rows = {2: dict(old, id=2, element_index=2, value="Draft OK")}
                if duplicate:
                    w.rows[1] = old
                p.repeated_insertions(w, [(step, prior)])
                p.extend(horizon.MOST, w, [(step, prior)], goal, "")
                self.assertEqual((len(p.insertions), len(p.receipts)), (0, 0) if duplicate else (1, 1))
                if not duplicate:
                    retry = dict(step, id=2)
                    before = p.before(w, retry, goal, "")
                    self.assertFalse(p.already_inserted(goal, retry, before, []))
                    w.rows[2]["value"] = "Draft OKOK"
                    p.extend(horizon.MOST + 1, w, [(retry, before)], goal, "")
                    self.assertEqual(p.limit, horizon.MOST + horizon.PATIENCE)
                    self.assertTrue(p.already_inserted(goal, retry, p.before(w, retry, goal, ""), []))

    def test_uncertain_selection_or_replacement_does_not_renew_once(self):
        goal = "Append Ada to row 1 once."
        for observed in ("Draft", "Draft Ada", "Draft Ada!", "Ada"):
            with self.subTest(observed=observed):
                w = rig.Page(dict(role="Edit", label="Row 1", value="Draft", focused=True))
                progress = horizon.Progress(w)
                step = dict(do="type", text=" Ada")
                prior = progress.before(w, step, goal, "")
                self.assertFalse(progress.already_inserted(goal, step, prior, []))
                w.rows[1]["value"] = observed
                progress.repeated_insertions(w, [(step, prior)])
                self.assertEqual(bool(progress.insertions), observed == "Draft Ada")
                replace = dict(do="set", id=1, value="Revised")
                self.assertFalse(progress.already_inserted(goal, replace, progress.before(w, replace, goal, ""), []))
                w.rows[1]["value"] = "Revised"
                retry = dict(do="set", id=1, value=" Ada", add=True)
                self.assertTrue(progress.already_inserted(goal, retry, progress.before(w, retry, goal, ""), []))

    def test_noise_does_not_turn_repeated_edits_or_presses_into_progress(self):
        for kind in ("ignored", "toggle", "click"):
            with self.subTest(kind=kind), patch.object(horizon, "MOST", 12):
                w = Stage()
                def noise(row, value=""):
                    w.did.append(value)
                    w.mark(f"Received message {len(w.did)}")
                    if kind == "toggle":
                        row["value"] = value
                if kind == "click":
                    w.click = noise
                else:
                    w.rows[1].update(role="Edit", label="Notes")
                    w.set = noise
                def plan(text):
                    n = len(w.did)
                    step = dict(do="click", id=1) if kind == "click" else dict(do="set", id=1, value=f"Label {n % 2}")
                    return [step, dict(do="look")]
                p, d = planner(w, plan)
                result = p.run("Keep working on the render until I say stop", w, pilot.LOCAL_TURNS, d)
                self.assertEqual((result["status"], len(w.did)), ("ask", 12))

    def test_what_began_early_is_known_to_the_next_planner(self):
        """He said "open Notion", it had opened Notepad while he talked, and the conversation filled up in the middle of the rest."""
        w, made = Stage(), []
        def make():
            b = Script(lambda text: [dict(do="done", expect=[dict(shows="Rendered layer 6")])] if len(w.did) == 6 else "click 1\nlook\n")
            made.append(b)
            return b
        p, d = planner(w, lambda text: "")
        p.brain, early = make(), begun.Begun()
        early.text = "open Notepad, open Spotify"
        part = begun.Part(early, "open Notepad")
        part.done, part.steps = True, [dict(do="open", name="Notepad")]
        part.ran = part.steps
        early.parts.append(part)
        def renew():
            p.brain = make()
            return True
        p.renew = renew
        with patch.object(pilot, "full", lambda x: len(w.did) == 3):
            result = p.run(WORK, w, pilot.LOCAL_TURNS, d, begun=early)
        self.assertEqual((result["status"], len(w.did), len(made)), ("done", 6, 2))
        self.assertTrue(all("Notepad was already opened" in b.prompts[0] for b in made))

    def test_until_i_say_stop_is_not_dictation(self):
        self.enterContext(patch.object(pilot, "time", PageClock()))
        for goal in ("Play a full game of chess and look for good moves", "Play a full game of chess and think a few moves ahead",
                     "Play chess and take a turn whenever the opponent moves",
                     "Play chess and think through move options", "Play chess and look through three candidate moves each turn",
                     "Play chess to the end", "Play chess until the game is over", "Play chess until I tell you to stop",
                     "Play a full game of chess and play the opening aggressively",
                     "Play a full game of chess and trade queens at the start of the middlegame",
                     "Play chess until checkmate in this game", "Play chess until the end of the game as Black",
                     "Play a full game of chess and look for mate in two",
                     "Play a full game of chess and try to reach the end of the opening without losing a pawn",
                     "Play a full game of chess and look for mate in two every turn",
                     "Play chess until I say ‘stop’",
                     "Play chess until the game's over",
                     "Play chess for as long as it takes",
                     "Play chess until you reach the end of this game",
                     "Play a full game of chess and watch out for mate in one",
                     "Play chess until the end of our game", "Play chess until the end of this game please",
                     "Play a full game of chess and go with the Sicilian Defense for the opening",
                     "Play chess until checkmate, then let me play the next game",
                     "Play a full game of chess and think about your last move before choosing the next one",
                     "Play chess with a plan for the opening", "Play chess and use the Italian opening", "Play chess and stop at checkmate",
                     "Play the full chess game and stop when it ends", "Play the full chess game, then hand control back",
                     "Continue playing chess, then hand control back", "Play a full game of chess and use the Sicilian Defense for the opening",
                     "Play chess and stop at checkmate, and on your fifth move develop a knight", "Keep playing chess",
                     "Play a full game of chess, but on your fifth move develop a knight", "Play chess and on move 8 capture the rook",
                     "Play a full game of chess, but move your queen only on move 10",
                     "Play chess and castle only on move 5", "Play chess and develop the knight only on move 5", "Play a full game of chess and on your fifth move develop a knight",
                     "Play chess and don’t stop after the fifth move", "Play chess and don’t stop on move 3", "Play chess and look for tactics two moves ahead", "Play chess and look for three candidate moves each turn",
                     "Play a full game of chess and compare two candidate moves each turn", "Play chess and evaluate the best three moves each time",
                     "Play a full game of chess for me", "Play a game of chess for me and don’t stop after three moves",
                     "Play chess until I say stop", "Play a game of chess for me until I tell you to stop",
                     "Play chess until I say “stop”", 'Play chess until I say "stop"'):
            with self.subTest(goal=goal):
                w, offered = Stage(True), []
                def plan(text):
                    if len(w.did) == 6 and not offered:
                        offered.append(text)
                        return [dict(do="done", say="I finished.", expect=[dict(shows="Move e2 e4")])]
                    return play(w)
                p, d = planner(w, plan)
                r = p.run(goal, w, pilot.LOCAL_TURNS, d)
                self.assertEqual((r["status"], len(offered), w.did), ("done", 1, ["Square " + x for x in PLAY]))
                self.assertEqual(r["proof"], [dict(shows="White won by checkmate")])
                self.assertIn("Goal: " + json.dumps(goal, ensure_ascii=False), p.brain.prompts[0])
        self.assertTrue(horizon.chess("Play chess and don't stop until I say stop", None, []))
        for other in ("Play chess for one move until I say stop", "How should I play chess until I say stop?",
                      "Play chess for three moves or until I say stop", "Play chess for two minutes or until I say stop",
                      "Play chess for 3 moves", "Play chess for three moves", "Play chess for twenty five moves", "Play chess for two full moves",
                      "Play chess until you reach the end of the opening and think one move ahead",
                      "Play chess and look for mate in two but get mate in three",
                      "Play chess until you spot mate in two",
                      "Play chess and look for a mate in two, then play it",
                      "Play chess but don't keep playing until you reach the end of the game. Leave me a winning position.",
                      "Play chess until the game ends as long as you're winning",
                      "Play chess only while winning",
                      "Play chess until my next meeting",
                      "Play chess unless someone calls",
                      "Play chess and do not play to the end",
                      "Play chess but quit if the position is lost",
                      "Play chess until checkmate in two", "Play chess for mate-in-3", "Play chess and get mate in one",
                      "Play chess until the end of the opening", "Play chess until the end of our game’s opening",
                      "Play chess to the middle of the game", "Play chess until the start of the game",
                      "Play chess through the beginning of the middle game", "Play chess to the end of my opening",
                      "Play chess through the end of the first phase",
                      "Play chess and play the opening aggressively, then I'll play the middlegame",
                      "Play chess but stop and evaluate your last move",
                      "Play chess and stop before the end of the opening",
                      "Play a full game of chess but stop if I take over",
                      "Play chess, I'll finish after ten minutes",
                      "Play chess for the opening and then let me play", "Play chess against the computer for the opening",
                     "Play chess, but on move five castle as your final move", "Play chess then let me finish",
                     "Play chess and stop at checkmate, or after move 10", "Play the opening of this chess game, then stop",
                      "Play chess, open with e4 and stop after it", "Play chess for just the opening",
                      "Play chess and stop before checkmate", "Play chess and stop when the opening is over",
                      "Play chess and move your queen only on move 10, then stop",
                      "Play chess and on your fifth move castle, then stop", "Play chess and on move 5 castle, then please pause",
                      "Play chess, but only on move 5. I’ll play the rest.", "Play chess only on move 5", "Play chess until move 3", "Play chess but stop right on the fifth move", "Play chess until we are on the fifth move",
                      "Play chess, don’t stop at move 5, but only at move 10", "Play chess and pause when you reach move 10", "Play chess and stop on your fifth move", "Play chess and pause on the 3rd move",
                      "Play chess and on your fifth move develop a knight but stop after eight moves", "Play chess through move #13", "Play chess through move 13th", "Play chess until the 22nd move", "Play chess through the fifth move", "Play chess, calculate one move and play it, then stop", "Play chess through move number twelve",
                      "Play chess for just one move in advance", "Play chess and think two moves ahead but stop after five moves", "Play chess for a couple of moves", "Play a chess puzzle",
                      "Play chess, don't stop after three moves but stop after five moves",
                      "Play a full game of chess for two minutes", "Don't play a full game of chess",
                      "Say play chess until I say stop", 'Type "play chess until I say stop"', "Don't play chess",
                      "Play chess and say the moves", "Explain how to play chess", "Read ‘play chess’ aloud"):
            self.assertFalse(horizon.chess(other, None, []), other)

    def test_counted_turns_are_not_an_unbounded_game(self):
        for request in ("Continue playing chess for three turns", "Play a game of chess for one more turn",
                        "Keep playing chess for another turn", "Continue playing chess for 3 additional turns",
                        "Play chess through my fifth turn", "Finish this chess game but stop after two more turns",
                        "Play chess for the next three turns or until I say stop", "Play chess for twenty-five turns",
                        "Think three turns ahead, but only play chess for two turns"):
            with self.subTest(request=request):
                self.assertFalse(horizon.chess(request, None, []))
        for request in ("Play chess. Don't stop after three turns", "Play chess and think three turns ahead",
                        "Play chess and look for two candidate moves every turn", "Play chess, on your fifth turn castle"):
            with self.subTest(request=request):
                self.assertTrue(horizon.chess(request, None, []))

    def test_a_turn_per_reply_is_not_a_one_turn_limit(self):
        for goal in ("Play chess and take a turn whenever the opponent moves",
                     "Play chess. Take a turn each time my opponent moves.",
                     "Play chess and make a move whenever it is my turn.",
                     "Play a full game of chess. Whenever the opponent moves, take a turn.",
                     "Keep playing chess, and every time it's your turn, make a move.",
                     "Play chess and take a turn whenever the opponent moves until checkmate.",
                     "Play chess and take a turn whenever the opponent moves until I say stop."):
            self.assertTrue(horizon.chess(goal, None, []), goal)

    def test_a_recurring_turn_does_not_erase_other_limits_or_grant_permission(self):
        for goal in ("Play chess and take a turn when the opponent moves.",
                     "Play chess and make a move the next time it is my turn.",
                     "Play chess. When the opponent moves, take a turn.",
                     "Play chess and don't take a turn whenever the opponent moves.",
                     "Play chess. Ask me first. Whenever the opponent moves, take a turn.",
                     "Play chess and take a turn whenever the opponent moves, but ask before playing.",
                     "Play chess and take a turn whenever the opponent moves until I return.",
                     "Play chess and make a move whenever it is my turn, but stop after 3 turns.",
                     "Play chess for two turns. Whenever the opponent moves, take a turn.",
                     "Play chess and take a turn whenever I approve."):
            self.assertFalse(horizon.chess(goal, None, []), goal)
        self.assertFalse(horizon.chess("Whenever the opponent moves, take a turn.", Fake(title="Chess"), []))

    def test_recurring_turns_need_current_chess_context(self):
        goal = "Play this game and make a move whenever it is my turn"
        for title, request, chess in (("Connect Four", goal, False), ("Chess", goal, True),
                                      ("Practice", goal.replace("this game", "chess"), True)):
            with self.subTest(title=title):
                w = Stage(chess)
                w.title = title
                w.mark("Your turn")
                if not chess: w.rows[1]["label"] = "Column 4"
                p, d = planner(w, lambda text: [dict(do="fail", say="No further controls.")] if w.did else "click 1\nlook\n")
                with patch.object(horizon, "Match", wraps=horizon.Match) as match:
                    p.run(request, w, pilot.LOCAL_TURNS, d, talk=["user: I played chess yesterday"])
                self.assertEqual(w.did, [w.rows[1]["label"]])
                self.assertEqual(match.called, chess)
        for tail in ("?from=chess", "#lichess.org"):
            w = Fake(title="Connect Four", url="https://practice.invalid/connect-four" + tail)
            self.assertFalse(horizon.chess(goal, w, []), tail)

    def test_new_game_is_blocked_before_an_unrequested_click(self):
        for goal, state in (("Finish this chess game", "Black won\nMove 18"),
                            ("Play chess. Don't start a new game.", "Black won\nMove 18"),
                            ("Play a new game of chess", "Your turn")):
            with self.subTest(goal=goal):
                w = Stage(True)
                w.rows[1]["label"] = "New game"
                w.mark(state)
                def plan(text):
                    if len(p.brain.prompts) == 1: return "click 1\nlook\n"
                    return [dict(do="fail", say="No active game.")]
                p, d = planner(w, plan)
                result = p.run(goal, w, pilot.LOCAL_TURNS, d)
                self.assertEqual(w.did, [])
                self.assertNotEqual(result["status"], "done")

    def test_new_chess_game_allows_only_the_requested_launch(self):
        endings = {
            "mate": (" until checkmate", "White won by checkmate", "done"),
            "timeout": (" until checkmate", "White won on time", "fail"),
            "unknown win": (" until checkmate", "White won", "unverified"),
            "plain timeout": ("", "White won on time", "done"),
            "stalemate": (" until stalemate", "Draw by stalemate", "done"),
            "repetition": (" until stalemate", "Draw by repetition", "fail"),
            "unknown draw": (" until stalemate", "Game drawn", "unverified"),
        }
        clocks = ("at 5+3", "at 5|3", "at a rapid time control", "at a ten minute time control")
        accepted = ("play", "delayed", "route first", "lobby") + clocks
        pending = ("route first", "second route", "second origin")
        for case in accepted + tuple(endings) + ("second route", "second origin", "lobby redirect", "queued", "tab", "origin",
                                "stale", "rematch", "repeat", "other game", "analysis"):
            with self.subTest(case=case):
                w = Stage(True)
                w.title = "Chess"
                w.tabs = [dict(id=101, selected=True, label="Chess")]
                lobby = case in ("lobby", "lobby redirect") or case in clocks
                suffix = " " + case if case in clocks else "" if lobby else " and take a turn whenever the opponent moves"
                suffix, score, expected = endings.get(case, (suffix, "White won", "done"))
                goal = "Play a new game of chess" + suffix
                if lobby:
                    board, w.rows = w.rows, Stage().rows     # no squares at the lobby
                    w.url = "https://practice.invalid/lobby"
                button = "New Game" if lobby else "New game"
                w.rows[1]["label"] = button
                w.mark("Ready" if lobby else "Black won\nMove 18")
                reads = []
                def recent():
                    if w.did == [button]:
                        if len(reads) == (2 if case in pending else 1):
                            w.url = "https://practice.invalid/game/2"
                            if case == "second route": w.url = "https://practice.invalid/game/3"
                            if case == "second origin": w.url = "https://other.invalid/game/2"
                            w.mark("Your turn")
                        reads.append((w.url, w.words))
                    return w
                def click(row):
                    w.did.append(row["label"])
                    if len(w.did) == 1:
                        if lobby: w.rows = board
                        if case == "delayed" or case in pending:
                            if case in pending: w.url = "https://practice.invalid/game/2"
                            w.recent = recent
                            return
                        w.url = "https://other.invalid/game/2" if case == "origin" else "https://practice.invalid/game/2"
                        if case == "tab": w.tabs[0]["id"] = 102
                        if case == "repeat": w.rows[2]["label"] = "Rematch"
                        if case in ("other game", "lobby redirect", "analysis"):
                            w.title, route = ("Analysis", "analysis") if case == "analysis" else ("Connect Four", "connect-four?from=chess")
                            w.tabs[0]["label"], w.url = w.title, "https://practice.invalid/" + route
                            for i in range(1, len(w.rows)): w.rows[i]["label"] = f"Column {i}"
                            w.mark("Move 18" if case == "analysis" else "Your turn")
                            return
                        w.mark("White won" if case == "stale" else "Your turn")
                    else:
                        if case == "rematch": w.url = "https://practice.invalid/game/3"
                        w.mark(score)
                w.click = click
                def plan(text):
                    if not w.did:
                        return "click 1\nclick 3\nlook\n" if case == "queued" else "click 1\nlook\n"
                    if case == "queued": return [dict(do="fail", say="No fresh move.")]
                    if case == "delayed" and w.url.endswith("/board"): return "look\n"
                    if case == "repeat" and len(w.did) == 1:
                        return "click 2\nlook\n" if len(p.brain.prompts) == 2 else [dict(do="fail", say="No rematch.")]
                    if len(w.did) == 1 and case != "stale": return f"click {w.buttons.index('e2') + 1}\nlook\n"
                    return [dict(do="done", expect=[dict(shows=score)])]
                p, d = planner(w, plan)
                result = p.run(goal, w, pilot.LOCAL_TURNS, d)
                played = case in accepted or case in endings
                self.assertEqual(w.did, [button, "Square e2"] if played or case == "rematch" else [button])
                if case == "delayed": self.assertGreaterEqual(len(reads), 2)
                if case in pending:
                    self.assertEqual(reads[:2], [("https://practice.invalid/game/2", "Black won\nMove 18")] * 2)
                    self.assertGreaterEqual(len(reads), 3)
                if played:
                    self.assertEqual(result["status"], expected)
                    if expected == "done": self.assertEqual(result["proof"], [dict(shows=score)])
                else:
                    self.assertNotEqual(result["status"], "done")
                    if case in ("tab", "origin", "rematch", "second route", "second origin", "lobby redirect"):
                        self.assertEqual(result["status"], "stopped")

    def test_a_fresh_move_cannot_verify_an_old_win_or_a_chat_message(self):
        for state in ("old", "active", "other"):
            w = Stage(True)
            w.mark("White won" if state == "old" else "Your turn")
            def click(row):
                w.did.append(row["label"])
                if state == "other":
                    w.url = "https://practice.invalid/other"
                w.mark("White won\nMove 3" + ("\nYour turn" if state == "active" else ""))
            w.click = click
            def plan(text):
                if not w.did:
                    return play(w)
                return [dict(do="done", say="Victory", expect=[dict(shows="White won"), dict(shows="Move 3")])]
            p, d = planner(w, plan)
            result = p.run(GAME, w, pilot.LOCAL_TURNS, d)
            self.assertIn(result["status"], ("stopped", "unverified", "unproven"), state)
            self.assertEqual(len(w.did), 1)
            if state == "other":
                self.assertEqual(result["status"], "stopped")

    def test_stop_during_the_last_read_beats_success(self):
        w, final_reads = Stage(True), []
        def click(row):
            w.did.append(row["label"])
            w.mark("White won")
        w.click = click
        def plan(text):
            if not w.did:
                return play(w)
            def read():
                final_reads.append(1)
                p.halted = True
                return w
            w.read = read
            return [dict(do="done", expect=[dict(shows="White won")])]
        p, d = planner(w, plan)
        result = p.run(GAME, w, pilot.LOCAL_TURNS, d)
        self.assertTrue(final_reads)
        self.assertEqual((result["status"], len(w.did)), ("stopped", 1))
        self.assertNotIn("proof", result)

    def test_only_the_board_can_renew_chess_indefinitely(self):
        w = Stage(True)
        w.mark("Your turn\nMove 3")
        def noisy(row):
            w.did.append(row["label"])
            w.mark(f"Your turn\nMove 3\nOnline players {100 + len(w.did)}")
        w.click = noisy
        p, d = planner(w, lambda t: "click 1\nlook\n" if len(w.did) < 20 else "fail Stuck\n")
        result = p.run(GAME, w, pilot.LOCAL_TURNS, d)
        self.assertLessEqual(len(w.did), horizon.PATIENCE)
        self.assertNotEqual(result["status"], "done")
        progress, game = horizon.Progress(w), horizon.Match(w)
        for n in range(4, horizon.MOST + 40):
            w.mark(f"Move {n}. Your turn.")
            self.assertTrue(progress.update(w, True, [], 0, game))
            w.mark(f"Move {n - 1}. Your turn.")
            self.assertFalse(progress.update(w, True, [], 0, game))
            w.mark(f"Move {n}. Your turn.")
            self.assertFalse(progress.update(w, True, [], 0, game))
        w.mark("Move 200\nMove 201\nYour turn")
        self.assertFalse(progress.update(w, True, [], 0, game))

    def test_algebraic_moves_can_advance_while_the_turn_stays_ours(self):
        w = Stage(True)
        w.mark("Your turn")
        progress, game = horizon.Progress(w), horizon.Match(w)
        history = []
        for move in ("1. e4 e5", "2. Nf3 Nc6", "3. Bb5 a6", "4. Ba4 Nf6", "5. O-O Be7"):
            history.append(move)
            for sep, advanced in [("\n", True), (" ", False)]:
                w.mark("Your turn\n" + sep.join(history))
                self.assertEqual(progress.update(w, True, [], 0, game), advanced)
        self.assertEqual(horizon.ply("1. e4"), 1)
        self.assertEqual(horizon.ply("12... Rxd7+"), 24)
        self.assertEqual(horizon.ply("12. e8=Q#"), 23)
        self.assertEqual(horizon.ply("18. players"), 0)

    def test_separate_move_controls_advance_but_cannot_decide_a_game(self):
        def window(*values):
            return rig.Page(dict(role="Text", label="Your turn"),
                            *(v if isinstance(v, dict) else dict(role="Text" if v[:1].isdigit() else "Button", label=v)
                              for v in values))
        w = window("1.", "e4")
        game = horizon.Match(w)
        self.assertEqual(game.ply, 1)
        self.assertFalse(game.advance(w, True, True))
        for cells, count in [(("1.", "e4", "e5"), 2), (("1.", "e4", "e5", "2.", "Nf3"), 3),
                             (("2...", "Nc6"), 4), (("2", "Nf3", "Nc6", "3", "Bb5", "a6"), 6)]:
            w = window(*cells)
            self.assertTrue(game.advance(w, True, True))
            self.assertEqual(game.ply, count)
            self.assertFalse(game.advance(w, True, True))
        self.assertFalse(game.advance(window("1.", "e4", "e5"), True, True))
        self.assertFalse(game.advance(window("3.", "Bb5", "a6", "09:54"), True, True))
        w = window("4.", "Qxf7#", "White won")
        self.assertTrue(game.advance(w, True, True))
        w.rows[1]["label"] = ""
        self.assertFalse(game.result(dict(expect=[dict(shows="White won")]), w))
        for cells in [("1", "e4"), ("1", "e4", "e5", "3", "Bb5"), ("1..", "e4"),
                      ("4...", "c5", "a6"), ("5.", "a1", "b1", "c1"), ("8.", "Square a2"),
                      ("4.", "09:41", "Nf3"), ("4.", "White won", "Nf3"), ("1.", "2.", "players"),
                      ("13.", dict(role="Edit", value="e4")), ("2.", dict(role="Text", label="e4", is_password=True)),
                      ("3.", dict(role="TabItem", label="d4")), ("5.", dict(role="Link", label="Nc3"))]:
            self.assertEqual(horizon.table_ply(window(*cells)), 0, cells)

    def test_a_second_table_cannot_feed_a_frozen_game(self):
        def board(turn, *other):
            return rig.Page(dict(role="Text", label=turn),
                            *(dict(role="Text", label=label) for label in ("1.", "e4", "e5", *other)))
        w = board("Your turn")
        game, progress = horizon.Match(w), horizon.Progress(w)
        for n in range(2, 16):
            w = board("Your turn", "Other game", str(n) + ".", "Nf3", "Nc6")
            self.assertFalse(progress.update(w, True, [], 0, game))
            self.assertFalse(game.verified)
        # The pinned move panel may stop updating. A real handoff
        # still renews ordinary patience, never the counter allowance.
        for _ in range(6):
            self.assertTrue(progress.update(board("Opponent is thinking"), True, [], 0, game))
            self.assertFalse(game.verified)
            self.assertFalse(progress.update(board("Your turn"), False, [], 0, game))
        w = board("Your turn", "2.", "Nf3", "2...", "Nc6")
        self.assertTrue(progress.update(w, True, [], 0, game))
        self.assertTrue(game.verified)

    def test_only_actual_consistent_status_lines_can_finish(self):
        w = Stage(True)
        def verifies(label, claim):
            w.mark(label)
            return horizon.result(dict(proof=[dict(shows=claim)]), w)
        for label, claim in [("White wins: 18", "White wins"), ("Checkmate patterns", "Checkmate"),
                             ("White won\nBlack won", "White won"), ("1-0\n0-1", "1-0"),
                             ("White won\n0-1", "White won"), ("Black won\nGame drawn", "Black won")]:
            self.assertFalse(verifies(label, claim), label)
        for label in ["Game over\nWhite won by checkmate", "White won by checkmate\n1–0", "White won by checkmate."]:
            self.assertEqual(verifies(label, "White won"), "White won")

    def test_an_advancing_board_can_surpass_the_ordinary_allowance(self):
        w = Stage(True)
        w.mark("Move 1. Your turn.")
        def step(row):
            w.did.append(row["label"])
            n = len(w.did)
            w.mark("White won by checkmate" if n == horizon.MOST + 10 else f"Move {1 + n // 2}. Your turn.")
        w.click = step
        p, d = planner(w, lambda t: [dict(do="done", expect=[dict(shows="White won")])] if len(w.did) >= horizon.MOST + 10
                       else [dict(do="click", id=1), dict(do="look")])
        # The board is conclusive after the final input. No extra model
        # turn to say "done", even after crossing the ordinary allowance.
        p.brain.max_calls = horizon.MOST + 10
        result = p.run(GAME, w, pilot.LOCAL_TURNS, d)
        self.assertEqual((result["status"], len(w.did), result["calls"]), ("done", horizon.MOST + 10, horizon.MOST + 10))
        self.assertEqual(result.get("proof"), [dict(shows="White won by checkmate")])

    def test_result_uses_the_same_punctuation_as_the_proof(self):
        w = Stage(True)
        for claim, line, outcome in [("It's a draw", "It’s a draw.", "It's a draw"), ("1-0", "1–0", "1-0")]:
            w.mark(line)
            self.assertEqual(horizon.result(dict(proof=[dict(shows=claim)]), w), outcome)
            w.mark(line + "\nOpponent is thinking")
            self.assertFalse(horizon.result(dict(proof=[dict(shows=claim)]), w))

    def test_ending_lists_keep_required_alternatives_and_limits(self):
        preferred = "Play chess and preferably end with checkmate"
        for goal, result in (
            (preferred + ", or end in stalemate", "Draw by stalemate"),
            (preferred + " or end in stalemate", "White won by checkmate"),
            (preferred + ", or end in stalemate, or end in a draw by repetition", "Draw by repetition"),
            ("Play chess and end with checkmate or stalemate only", "Draw by stalemate"),
            ("Play chess until checkmate or stalemate only", "Draw by stalemate"),
            ("Play chess until checkmate, stalemate, a draw by repetition, whichever comes first", "Draw by repetition"),
        ):
            with self.subTest(goal=goal):
                self.assertTrue(horizon.chess(goal, None, []))
                self.assertIsNone(horizon.ending_mismatch(goal, [result]))
                self.assertEqual(horizon.ending_mismatch(goal, ["White won on time"])[0], "fail")
        for suffix in (" or stalemate", ", or preferably end in stalemate", ", or end in stalemate if possible"):
            self.assertIsNone(horizon.ending_mismatch(preferred + suffix, ["White won on time"]))
        optional = "Play chess until checkmate or stalemate if possible"
        self.assertTrue(horizon.chess(optional, None, []))
        self.assertIsNone(horizon.ending_mismatch(optional, ["White won on time"]))
        for goal in ("Play chess until checkmate, stalemate, or after 3 turns, whichever comes first",
                     "Play chess until checkmate or stalemate or I get home",
                     "Play chess until checkmate or stalemate, or I get home",
                     "Play chess until checkmate or stalemate only while I'm away"):
            self.assertFalse(horizon.chess(goal, None, []), goal)

    def test_chess_ending_list_does_not_erase_a_deadline(self):
        for goal in ("Play chess", "Play chess until checkmate or stalemate",
                     "Play chess and end in stalemate if possible, otherwise checkmate"):
            for tail in ("but no later than sunset", "not past my next call", "by lunchtime",
                         "but finish before my meeting", "and wrap up by 5 pm", "within half an hour",
                         "at 8:15", "at midnight at the latest", "but earlier if I'm losing",
                         "at my next alarm", "but 6:30 is the cutoff", "but only while I'm away"):
                self.assertFalse(horizon.chess(goal + ", " + tail, None, []), (goal, tail))
        for tail in ("then castle before attacking", "and develop the knight earlier if possible",
                     "then report the score when I get back", "then report who won", "then report the score by noon"):
            self.assertTrue(horizon.chess("Play chess until checkmate or stalemate, " + tail, None, []), tail)
        self.assertTrue(horizon.chess("Play chess by controlling the center", None, []))

    def test_chess_ending_time_and_questions_belong_to_their_directive(self):
        for goal in ("Play chess within the browser", "Play chess within this tab", "Play chess at my skill level",
                     "Play chess until checkmate or stalemate, then report the score at my next break",
                     "Play chess, then report the result within half an hour",
                     "Play chess, then analyze the position at noon"):
            self.assertTrue(horizon.chess(goal, None, []), goal)
        for question in ("report whether you win by checkmate or on time",
                         "report whether you win by checkmate or on time at my next break",
                         "tell me if we win by checkmate or by resignation"):
            goal = "Play chess, then " + question
            self.assertTrue(horizon.chess(goal, None, []), goal)
            self.assertEqual(list(horizon.required_endings(goal)), [])
            self.assertEqual(horizon.ending("You lost by checkmate", goal, [])[0], "done")
            self.assertEqual(horizon.ending("You lost by checkmate", "Win this chess game, then " + question, [])[0], "fail")
        for tail in ("within the next two days", "within my lunch break", "at my next break",
                     "and end with checkmate if possible or the bell rings",
                     "until checkmate or stalemate if possible, or I get home",
                     "then report the result but stop at noon",
                     "then report the score at my next break, but stop before lunch",
                     "then report whether you win by checkmate or on time and stop after 3 turns"):
            self.assertFalse(horizon.chess("Play chess, " + tail, None, []), tail)

    def test_chess_ending_marker_does_not_truncate_alternatives(self):
        for marker in ("will do", "only"):
            base = "Play chess and end with checkmate if possible, otherwise stalemate " + marker
            for join in (" or ", ", or "):
                goal = base + join + "a draw by repetition"
                self.assertTrue(horizon.chess(goal, None, []), goal)
                for result in ("Draw by repetition", "Draw by stalemate", "White won by checkmate"):
                    self.assertIsNone(horizon.ending_mismatch(goal, [result]), goal)
                self.assertEqual(horizon.ending_mismatch(goal, ["White won on time"])[0], "fail")
                self.assertFalse(horizon.chess(base + join + "my next meeting begins", None, []))
                self.assertFalse(horizon.chess("Play chess until checkmate, otherwise stalemate " + marker +
                                               join + "my next meeting begins", None, []))
            excluded = base + ", repetition is not allowed"
            self.assertEqual(horizon.ending_mismatch(excluded, ["Draw by repetition"])[0], "fail")

    def test_report_conditions_and_exclusions_are_not_choices(self):
        for tail in ["stalemate doesn’t count", "stalemate is not allowed", "stalemate would be a failure"]:
            result = horizon.ending_mismatch("Play chess and end with checkmate, " + tail, ["Draw by stalemate"])
            self.assertEqual(result[0], "fail", tail)
        permitted = "Play chess until checkmate or stalemate."
        for extra in ["If you end with checkmate, tell me how you did it.",
                      "Tell me whether you end with checkmate.", "When you win by checkmate, report it."]:
            self.assertIsNone(horizon.ending_mismatch(permitted + " " + extra, ["Draw by stalemate"]), extra)
        first = "Play chess and end with checkmate if possible, otherwise "
        for alternatives in ["stalemate or end in a draw by repetition",
                             "end in stalemate, repetition, or end in a draw by agreement"]:
            self.assertIsNone(horizon.ending_mismatch(first + alternatives + ", if possible.", ["White won on time"]))
            self.assertIsNone(horizon.ending_mismatch(first + alternatives, ["Draw by repetition"]))
            self.assertEqual(horizon.ending_mismatch(first + alternatives, ["White won on time"])[0], "fail")

    def test_advice_qualifies_its_own_list_of_endings(self):
        first = "Play chess and end with checkmate if possible"
        two = first + ", otherwise stalemate, if possible"
        three = two + ", otherwise a draw by repetition"
        self.assertEqual(list(horizon.required_endings(two + " please")), [])
        self.assertEqual(list(horizon.required_endings(three)), [["checkmate", "stalemate", "repetition"]])
        for won in ["White won by checkmate", "Draw by stalemate", "Draw by repetition"]:
            self.assertIsNone(horizon.ending_mismatch(three, [won]))
        for wanted in (three, two + " please, otherwise end in a draw by repetition",
                       first + ", otherwise if possible, end with stalemate, otherwise a draw by repetition"):
            self.assertEqual(horizon.ending_mismatch(wanted, ["White won on time"])[0], "fail")
            self.assertEqual(horizon.ending_mismatch(wanted, ["White won"])[0], "unverified")
        for optional in (two + " please", three + ", if possible", three + " if you can, please."):
            self.assertIsNone(horizon.ending_mismatch(optional, ["White won on time"]))
        self.assertEqual(list(horizon.required_endings(two + ". But end with checkmate.")), [["checkmate"]])
        self.assertEqual(list(horizon.required_endings(three + ". Also end with stalemate.")),
                         [["checkmate", "stalemate", "repetition"], ["stalemate"]])
        self.assertEqual(horizon.ending_mismatch(three + ". Also end with stalemate.", ["Draw by repetition"])[0], "fail")

    def test_end_preferences_do_not_require_an_optional_result(self):
        fallback = " and end with checkmate if you can, otherwise end with stalemate"
        preferences = " and end with checkmate if possible, otherwise end with stalemate, if possible"
        alternatives = " and end with checkmate if possible, otherwise stalemate, repetition, or a draw by agreement will do"
        for words, score, expected in (
            (" and end with checkmate", "White won on time", "fail"),
            (" and end with checkmate if possible", "White won on time", "done"),
            (", if possible, end with checkmate", "White won on time", "done"),
            (" until checkmate, then recap if possible", "White won on time", "fail"),
            (" and end in stalemate, if you can.", "Draw by repetition", "done"),
            (fallback, "White won by checkmate", "done"),
            (fallback, "Draw by stalemate", "done"),
            (fallback, "White won on time", "fail"),
            (fallback, "White won", "unverified"),
            (preferences, "White won on time", "done"),
            (preferences + ". But end with checkmate.", "Draw by stalemate", "fail"),
            (alternatives, "White won by checkmate", "done"),
            (alternatives, "Draw by stalemate", "done"),
            (alternatives, "Draw by repetition", "done"),
            (alternatives, "Draw by agreement", "done"),
            (alternatives, "Draw by insufficient material", "fail"),
            (alternatives, "Game drawn", "unverified"),
            (" and end with checkmate if possible, otherwise stalemate or a draw by repetition", "White won on time", "fail"),
            (" and end with checkmate or end in stalemate", "Draw by stalemate", "done"),
            (" and end with checkmate if possible or stalemate", "Draw by stalemate", "done"),
            (". If possible, end in stalemate. If not, end with checkmate.", "Draw by stalemate", "done"),
            (" and end with checkmate, failing that, stalemate", "Draw by stalemate", "done"),
            (" and end with checkmate if you can or, failing that, end with stalemate", "Draw by stalemate", "done"),
            (" and end with checkmate if possible, but end with stalemate", "White won by checkmate", "fail"),
            (" and end with checkmate if you can keep your queen", "White won on time", "fail"),
            (" and end with checkmate if possible, otherwise recap the stalemate", "White won on time", "done"),
            (" and end with checkmate if possible, otherwise stalemate tactics are fine", "White won on time", "done"),
        ):
            with self.subTest(words=words, score=score):
                w = Stage(True)
                w.mark("Your turn")
                def click(row):
                    w.did.append(row["label"])
                    w.mark(score)
                w.click = click
                def plan(text):
                    if not w.did:
                        return [dict(do="click", id=w.buttons.index("e2") + 1), dict(do="look")]
                    return [dict(do="done", expect=[dict(shows=score)])]
                p, d = planner(w, plan)
                result = p.run("Play chess" + words, w, pilot.LOCAL_TURNS, d)
                self.assertEqual(w.did, ["Square e2"])
                self.assertEqual(result["status"], expected)
                if expected == "done":
                    self.assertEqual(result["proof"], [dict(shows=score)])

    def test_bot_challenge_is_play_not_advice(self):
        for goal in ("Beat this chess bot.", "Can you play against the computer for me?",
                     "Alright, without cheating, crush this bot. In chess.", "Please take on the bot fair and square."):
            w = Stage(True)
            w.title = "Play Chess Against the Computer"
            calls = []
            def plan(text):
                calls.append(text)
                if len(calls) == 1:
                    return [dict(do="answer", say="Try e4.")]
                return play(w)
            p, d = planner(w, plan)
            result = p.run(goal, w, pilot.LOCAL_TURNS, d)
            self.assertIn("Play this game to the end.", calls[0], goal)
            self.assertEqual(w.did, ["Square " + x for x in PLAY], goal)
            self.assertEqual(result["status"], "done", goal)
            self.assertEqual(result["proof"], [dict(shows="White won by checkmate")])

    def test_challenge_must_be_direct_and_on_the_current_board(self):
        w = Stage(True)
        self.assertFalse(horizon.chess("Beat this bot.", w, ["user: Open chess.com"]))
        w.title = "Chess against the computer"
        for goal in ("How can I beat this bot?", "Don't beat the bot.", "Type 'beat the bot'.",
                     "Can you tell me how to beat this chess bot?", "I want to beat the bot.",
                     "Play against this bot for two moves.", "Beat this bot, then send the score.",
                     "Beat this chess bot but stop after the opening.", "Beat this bot, ask before moving."):
            self.assertFalse(horizon.chess(goal, w, ()), goal)
        self.assertTrue(horizon.requires_approval("Beat this chess bot, ask me before every move.", w))

    def test_move_is_not_the_game(self):
        w = Stage(True)
        calls = []
        def plan(text):
            calls.append(text)
            if len(calls) in (1, 5, 11, 15):
                return [dict(do="bad input")]
            if len(calls) == 9:
                return [dict(do="done", say="I won.", expect=[dict(shows="Move e2 e4")])]
            return play(w)
        p, d = planner(w, plan)
        result = p.run(GAME, w, pilot.LOCAL_TURNS, d)
        self.assertEqual(w.did, ["Square " + x for x in PLAY])
        self.assertEqual(result["status"], "done")
        self.assertEqual(result["proof"], [dict(shows="White won by checkmate")])
        self.assertEqual(result["repairs"], 5)
        self.assertTrue(all(GAME in x for x in calls))
        self.assertTrue(all("Continue with the same goal." in x for x in calls[1:]))

    def test_conversation_fills_mid_job(self):
        w, made = Stage(), []
        def plan(text):
            if len(w.did) == 36:
                return [dict(do="done", expect=[dict(shows="Rendered layer 36")])]
            return "click 1\nlook\n"
        def make(*a, **k):
            b = Script(plan)
            b.long = 4000
            made.append(b)
            return b
        p, d = planner(w, plan)
        p.brain = make()
        s = app.Session.__new__(app.Session)
        s.terppilot, s.host = p, Fake(addons={}, prompt=lambda a: "")
        p.renew = s.next_planner
        with patch.object(app.brains, "make", make), patch.object(app.parts, "now", return_value={"brain": {"use": "local"}}), patch.object(app.parts, "about", return_value=""):
            result = p.run(WORK, w, pilot.LOCAL_TURNS, d)
        self.assertEqual((result["status"], len(w.did), len(result["steps"])), ("done", 36, 36))
        self.assertGreater(len(made), 2)
        self.assertTrue(all(b.closed for b in made[:-1]) and not made[-1].closed)
        for b in made:
            self.assertIn("Adjust", b.prompts[0])
            self.assertIn(WORK, b.prompts[0])      # what is new has to know what it is for
        self.assertNotIn("look wait", made[0].prompts[0] + made[0].prompts[1])      # an ordinary request is not told about long ones
        self.assertTrue(all(WORK in x for b in made for x in b.prompts[4:]))
        self.assertIn("earlier steps omitted", made[-1].prompts[-1])

    def test_user_limit_and_stale_order(self):
        w = Stage()
        p, d = planner(w, lambda t: "click 1\nlook\n")
        r = p.run(WORK, w, 3, d)
        self.assertEqual((r["calls"], len(w.did)), (3, 3))
        expired = []
        p.gone = lambda: bool(expired)
        p.brain = Script(lambda t: expired.append(1) or "click 1\nlook\n")
        self.assertEqual(p.run(WORK, w, pilot.LOCAL_TURNS, d)["status"], "stopped")
        self.assertEqual(len(w.did), 3)

    def test_no_progress(self):
        w = Stage()
        for value in (lambda n: "unchanged", lambda n: f"Clock 0:{n:02}", lambda n: str(n % 2)):
            w.did.clear()
            w.click = lambda row: (w.did.append(1), w.mark(value(len(w.did))))
            p, d = planner(w, lambda t: "click 1\nlook\n")
            r = p.run(WORK, w, pilot.LOCAL_TURNS, d)
            self.assertEqual(r["status"], "unverified")
            self.assertLessEqual(r["calls"], horizon.PATIENCE + 2)

    def test_a_stale_opponent_label_cannot_hide_a_new_turn_or_result(self):
        for status, field, fresh in (("Opponent is thinking", "words", "Playing White. Your turn. Click a piece."),
                                     ("Opponent is thinking", "ocr", "White won by checkmate"),
                                     ("Opponent is thinking", "ocr", "It’s your move!"),
                                     ("Ready", "ocr", "It's your move!")):
            w, ticks = Stage(), Fake(now=0)
            w.mark(status)
            w.rows[1].update(role="Text", label="Other status")
            w.ocr = "Checkmate in 3? Wait for your turn."
            def read():
                if ticks.now >= 2:
                    setattr(w, field, fresh)
                    if field == "words":
                        w.rows[1]["label"] = fresh
                return getattr(w, field)
            clock = Fake(monotonic=lambda: ticks.now, sleep=lambda n: setattr(ticks, "now", ticks.now + n))
            with patch.object(horizon, "time", clock):
                got = horizon.Progress(w).still(w, lambda: ticks.now >= 6, read, True, True)
                self.assertEqual(got, fresh)
                self.assertLess(ticks.now, 5)
                self.assertEqual(w.rows[len(w.rows)]["label"], status)
                ticks.now = 0
                self.assertEqual(horizon.Progress(w).still(w, lambda: ticks.now >= 6, lambda: fresh, True, True), fresh)
                self.assertLess(ticks.now, 1)

    def test_other_tabs_cannot_wake_or_finish_this_board(self):
        w, ticks = Stage(), Fake(now=0)
        w.mark("Opponent is thinking")
        w.tabs = [dict(label="Your turn! - Other board"), dict(label="Checkmate - Chess News")]
        w.words = w.ocr = "\n".join(t["label"] for t in w.tabs)
        w.rows[1].update(role="Text", label="Checkmate in 3?")
        proof = dict(expect=[dict(shows="Checkmate")])
        self.assertFalse(horizon.board_ready(w))
        self.assertFalse(horizon.result(proof, w))
        def read():
            if ticks.now > 30:
                w.rows[1]["label"] = "Your turn."
            return w.rows[1]["label"]
        clock = Fake(monotonic=lambda: ticks.now, sleep=lambda n: setattr(ticks, "now", ticks.now + n))
        with patch.object(horizon, "time", clock):
            got = horizon.Progress(w).still(w, lambda: ticks.now >= 40, read, True, True)
        self.assertEqual(got, "Your turn.")
        self.assertTrue(30 < ticks.now < 33)
        w.mark("White won by checkmate")
        self.assertFalse(horizon.result(proof, w))   # a turn is still active on this board
        w.rows[1]["label"] = ""
        self.assertTrue(horizon.result(proof, w))

    def test_wait_on_an_actual_status(self):
        w, marks = Stage(), []
        for status, game in (("Exporting 0%", False), ("Waiting for your opponent…", True)):
            w.mark(status)
            progress = horizon.Progress(w)
            ticks = Fake(now=0)
            def advance(amount):
                ticks.now += amount
            def read():
                if ticks.now > 601:
                    w.mark("Finished")
                elif not game:
                    w.mark(f"Exporting {int(ticks.now / 7)}%")
                return w.words
            clock = Fake(monotonic=lambda: ticks.now, sleep=advance)
            with patch.object(horizon, "time", clock):
                got = progress.still(w, lambda: ticks.now > 610, read, True, game, marks.append)
            self.assertEqual(got, "Finished")
            self.assertGreater(ticks.now, 600)
        self.assertEqual(len(marks), 2)
        for ready in ("Your turn", "Playing White. Your turn. Click a piece.", "It's your move!", "White won by checkmate"):
            w.mark(ready)
            ticks.now = 0
            with patch.object(horizon, "time", clock):
                got = horizon.Progress(w).still(w, lambda: ticks.now > 2, lambda: w.words, True, True)
            self.assertEqual(got, ready)
            self.assertLess(ticks.now, 1)
        self.assertFalse(horizon.board_ready(Fake(text="Checkmate in 3? Wait for your turn.")))
        w.mark("Exporting…")
        p = horizon.Progress(w)
        with patch.object(horizon, "time", clock):
            ticks.now = 0
            self.assertIsNone(p.still(w, lambda: ticks.now >= 2, read, True))
            self.assertLess(ticks.now, 2.1)
            ticks.now = 0
            def changed():
                w.url = "https://other.invalid/"
                return "Another page"
            self.assertEqual(p.still(w, lambda: ticks.now >= 5, changed, True), "Another page")
        for status in ("Exporting 100%", "Exporting failed", "Exporting files", "Opponent's turn"):
            w.mark(status)
            self.assertFalse(horizon.waiting(w, False))
        w.mark("Saving…")
        w.rows[1].update(label="Failed", role="StatusBar")
        self.assertFalse(horizon.waiting(w, False))
        w.rows[1]["label"] = "Ready"
        w.rows[len(w.rows)]["role"] = "Edit"
        self.assertFalse(horizon.waiting(w, False))

    def test_complete_moves_and_split_cells_need_to_share_a_list(self):
        def board(n, gap):
            return rig.Page(dict(role="Text", label="Your turn"), dict(role="Text", label="1. d4 d5"),
                            *(dict(role="Text", label=v) for v in gap), dict(role="Text", label=f"{n}."),
                            dict(role="Button", label="Nf3"), dict(role="Button", label="Nc6"))
        w = board(2, ["Other game"])
        game, progress = horizon.Match(w), horizon.Progress(w)
        for n in range(3, 13):
            self.assertFalse(progress.update(board(n, ["Other game"]), True, [], 0, game))
            self.assertFalse(game.verified)
        self.assertEqual(horizon.table_ply(board(4, ())), 8)

    def test_a_colour_supplied_now_takes_precedence_over_old_talk(self):
        history = ["user: I am playing black"]
        for goal in ("Win this game of chess as White", "Win this chess game playing as White",
                     "Play chess and win or draw as White", "Win or draw this chess game as White",
                     "Play chess and win or draw by repetition as White",
                     "Play chess against the computer, playing as White, and win",
                     "Play chess as White against me and win", "Play chess as White and win"):
            self.assertEqual(horizon.ending("White won", goal, history)[0], "done", goal)
            self.assertEqual(horizon.ending("Black won", goal, history)[0], "fail", goal)
        for goal in ("Play chess against me, I’m White, and win",
                     "Play chess as Black and win or draw as White",
                     "Win as White or as Black", "Play chess as White and win, you are Black"):
            self.assertEqual(horizon.ending("White won", goal, [])[0], "unverified", goal)
        self.assertEqual(horizon.ending("White won", "Play chess and win", ["assistant: You play White"])[0], "unverified")

    def test_win_or_draw_with_an_opponent_keeps_the_outcome_requirement(self):
        for goal in ("Play chess and win or draw against the computer.",
                     "Play chess and win or draw versus a bot. Tell me who won.",
                     "Play chess until you win or draw against me.",
                     "Play chess and win or draw as White against the computer."):
            with self.subTest(goal=goal):
                for draw in ("Stalemate", "Draw by repetition", "1/2-1/2"):
                    self.assertEqual(horizon.score_result(draw, goal, [])[0], "done")
                self.assertEqual(horizon.score_result("You lost", goal, [])[0], "fail")
                self.assertEqual(horizon.score_result("Game over", goal, [])[0], "unverified")
        qualified = "Play chess and win or draw by repetition against the computer."
        self.assertEqual(horizon.ending("Draw by repetition", qualified, [])[0], "done")
        self.assertEqual(horizon.ending("Stalemate", qualified, [])[0], "fail")
        for goal in ("Play chess and win against the computer.",
                     "Play chess and win or draw against the computer, but only a win counts.",
                     "Win this chess game. Don't let Black win or draw against the computer.",
                     "Play chess and win or draw a map against the computer."):
            self.assertEqual(horizon.ending("Stalemate", goal, [])[0], "fail", goal)
        self.assertFalse(horizon.chess("Win or draw against the computer.", Fake(title="Chess"), []))

    def test_win_or_draw_can_accept_a_draw_but_never_a_loss(self):
        w = Stage(True)
        w.title = "Chess practice"
        for goal in ("Win or draw", "Win or draw this chess game", "Play chess and win or draw"):
            self.assertTrue(horizon.chess(goal, w, []), goal)
            for outcome in ("Game drawn", "Draw by repetition", "Stalemate", "1/2-1/2", "You won"):
                self.assertEqual(horizon.ending(outcome, goal, [])[0], "done", (goal, outcome))
            self.assertEqual(horizon.ending("You lost", goal, [])[0], "fail")
            self.assertEqual(horizon.ending("Game over", goal, [])[0], "unverified")
        self.assertEqual(horizon.ending("Stalemate", "Win this chess game; don’t let Black win or draw", [])[0], "fail")
        self.assertEqual(horizon.ending("Draw by repetition", "Play chess until you win, not just until you win or draw", [])[0], "fail")
        self.assertEqual(horizon.ending("White won", "Play chess against me and win; playing as White, I’ll open with e4", [])[0], "unverified")
        self.assertEqual(horizon.ending("Draw by repetition", "Play chess and win or draw", [])[0], "done")
        self.assertEqual(horizon.ending("Stalemate", "Play chess and win or draw a map", [])[0], "fail")
        qualified = "Play chess and win or draw by repetition"
        self.assertEqual(horizon.ending("Stalemate", qualified, [])[0], "fail")
        self.assertEqual(horizon.ending("Game drawn", qualified, [])[0], "fail")
        self.assertEqual(horizon.ending("Draw by repetition", qualified, [])[0], "done")
        self.assertEqual(horizon.ending("You lost", "Play chess until you win or draw", [])[0], "fail")
        self.assertFalse(horizon.chess("Win or draw", None, []))
        self.assertFalse(horizon.chess("Write win or draw", w, []))
        self.assertFalse(horizon.chess("Win or draw a map", w, []))
        self.assertFalse(horizon.chess("Win or draw in another app", w, []))
        self.assertFalse(horizon.chess("Win or draw. Open with Notepad", w, []))
        self.assertFalse(horizon.chess("Win or draw. Open with e4 and stop", w, []))
        self.assertFalse(horizon.chess("Win or draw in two moves", w, []))
        self.assertEqual(horizon.ending("You lost", "Play chess", [])[0], "done")

    def test_timed_followup_needs_more_than_game_proof(self):
        for task, missing in (("analyze the position at noon", "analysis"),
                              ("review the game after dinner", "analysis"),
                              ("report whether you win by checkmate or on time at my next break", "report"),
                              ("do not report the result at noon", ""),
                              ("don't tell me the result at noon", ""),
                              ("never analyze the position at closing time", ""),
                              ("tell me the score within half an hour", "report"),
                              ("tell me the result at the time limit", "report"),
                              ("report who won within the time remaining", "report"),
                              ("tell me the result", ""),
                              ("report the result", "")):
            w = Stage(True)
            w.title = "Chess"
            w.mark("Your turn")        # the following result belongs to this active game
            def click(row):
                w.did.append(row["label"])
                w.mark("Stalemate")
            w.click = click
            p, d = planner(w, lambda t: [dict(do="done", say="I won and scheduled it!", expect=[dict(shows="Stalemate")])] if w.did else play(w))
            got = p.run("Play chess, then " + task, w, pilot.LOCAL_TURNS, d)
            self.assertEqual((got["status"], len(w.did)), ("unproven" if missing else "done", 1), (task, got))
            self.assertIn("stalemate", got["say"].lower())
            self.assertNotIn("I won", got["say"])
            self.assertEqual("couldn't schedule" in got["say"], bool(missing))
            if missing:
                self.assertIn(missing, got["say"])

    def test_report_without_an_active_board_cannot_verify_a_result(self):
        w = Stage(True)
        w.title = "Chess"
        def click(row):
            w.did.append(row["label"])
            w.mark("Stalemate")
        w.click = click
        p, d = planner(w, lambda t: play(w))
        r = p.run("Play chess, then tell me the result", w, pilot.LOCAL_TURNS, d)
        self.assertEqual((len(w.did), r["status"]), (1, "unverified"))
        self.assertNotIn("proof", r)

    def test_play_speed_is_not_a_deadline(self):
        for speed in ("a rapid time control", "blitz time controls", "my usual pace", "a classical time control", "5+3", "a ten minute time control"):
            self.assertTrue(horizon.chess("Play chess at " + speed, None, []), speed)
            self.assertFalse(horizon.chess("Play chess at " + speed + ", but stop by noon", None, []), speed)

    def test_real_deadlines_survive_clock_settings_and_reports(self):
        for suffix in ("finish at closing time", "stop at my usual bedtime", "stop at the time limit",
                       "finish within the time remaining", "pause at the agreed time",
                       "at 5+3, but stop at dinner", "at a rapid time control, but finish at closing time",
                       "report the result at noon, but finish at closing time"):
            self.assertFalse(horizon.chess("Play chess, " + suffix, None, []), suffix)
        for suffix in ("at 5+3, then play again", "at 5+3 or start a rematch", "at 5+30pm"):
            self.assertFalse(horizon.Match(Stage(True), goal="Play a new game of chess " + suffix).start, suffix)

    def test_repaired_game_keeps_its_report_without_a_second_launch(self):
        w = Stage(True)
        self.assertFalse(horizon.Match(w, goal="Play a new game of chess", allow_start=False).start)
        game = horizon.Match(w, goal="Play chess, then report the result at noon", allow_start=False)
        self.assertEqual(game.followup.reminder("Stalemate")[0]["at"], "12:00")

    def test_clocks_only_schedule_a_clear_request_for_a_result(self):
        for rest in ("don't report the result at noon", "report the score within an hour",
                     "report the result at my next break", "analyze the position at noon",
                     "tell me the result at noon if you win", "if you win, tell me the result at noon",
                     "report the result at noon and show me the score at midnight",
                     "report the result at noon and when I return", "tell me who won at 13pm",
                     "tell me who won at 0am", 'type "report the result at noon"'):
            self.assertIsNone(horizon.FollowUp("Play chess, then " + rest).reminder("White won"), rest)
        self.assertIsNone(horizon.FollowUp("Play chess, then report the score at noon").reminder("White won"))
        self.assertIsNone(horizon.FollowUp("Play chess, then report who won at noon").reminder("Checkmate"))
        self.assertIsNone(horizon.FollowUp("Play chess, then report the result at noon").reminder("Game over"))
        for phrase, clock in (("at noon", "12:00"), ("at 3:45 pm", "15:45"), ("at midnight", "00:00")):
            detail = horizon.FollowUp("Play chess, then tell me who won " + phrase)
            self.assertEqual(detail.reminder("White won")[0]["at"], clock)

    def test_verified_result_outweighs_the_planner(self):
        for goal, result, want in (("Win or draw", "You lost", "fail"), ("Win or draw", "Stalemate", "done"),
                                   ("Play chess as White to win or resign", "You lost", "fail"),
                                   ("Play chess and play to win", "You lost", "fail"),
                                   ("Play chess with me and play to win", "You lost", "fail"),
                                   ("Play chess and win or draw. Open with e4", "Stalemate", "done"),
                                   ("Play chess and win or draw. Don’t coach me", "Stalemate", "done"),
                                   ("Play chess until we win or until we lose", "You lost", "done"),
                                   ("Play chess until we lose or until we win", "You lost", "done"),
                                   ("Play chess and win or draw as White", "Stalemate", "done")):
            w = Stage(True)
            w.title = "Chess"
            def click(row):
                w.did.append(row["label"])
                w.mark(result)
            w.click = click
            p, d = planner(w, lambda t: [dict(do="done", say="I won!", expect=[dict(shows=result)])] if w.did else play(w))
            r = p.run(goal, w, pilot.LOCAL_TURNS, d)
            self.assertEqual((r["status"], len(w.did)), (want, 1), goal)
            self.assertNotIn("I won", r["say"])

    def test_an_opening_instruction_stays_in_a_one_move_request(self):
        goal = "Play chess for one move. Open with e4."
        w = Stage(True)
        p, d = planner(w, lambda t: play(w) if len(w.did) < 2 else
                       [dict(do="done", say="Played e4.", expect=[dict(shows="Move e2 e4")])])
        result = p.run(goal, w, pilot.LOCAL_TURNS, d)
        self.assertIn(goal, p.brain.prompts[0])
        self.assertEqual((result["status"], w.did), ("done", ["Square e2", "Square e4"]))

    def test_earlier_stops_and_move_limits_survive_a_recap(self):
        for goal in ("Play chess until the game ends. Earlier if the call starts.",
                     "Play chess until checkmate, or before my meeting.",
                     "Play chess until checkmate, or when I get back. Explain your best move.",
                     "Play chess for three moves. Start with Nf3. Describe the final move.",
                     "Play chess and win or draw. Stop after three moves. Explain your best move.",
                     "Play chess and explain your best move before playing it."):
            self.assertFalse(horizon.chess(goal, None, []), goal)
        self.assertFalse(horizon.chess("Explain how to play chess. Describe the final move.", None, []))
        self.assertFalse(horizon.chess("Win or draw. Start with Notepad. Describe the final move.", Fake(title="Chess"), []))

    def test_coaching_and_personal_deadlines_do_not_authorize_a_game(self):
        for goal in ("Play chess as my coach and show me the best move",
                     "I don’t want you to play chess. Don’t coach me.",
                     "Don't coach me to play chess.",
                     "Play chess. Don't play chess.",
                     "Play chess, but don't play the whole game.",
                     "Play chess, but don't play a full game of chess.",
                     "Play a full game of chess, but don’t play the game.",
                     "Play chess as my coach. Explain your best move.",
                     "Play chess as a chess teacher. Explain your best move.",
                     "Play chess for one move. Don’t coach me.",
                     "Play a full game of chess. Don’t coach me. Give control back after two moves.",
                     "Play chess and coach me on the first move.",
                     "Play chess and show me the best move",
                     "Play chess until we win or lose, whichever comes first, or before my meeting.",
                     "Play chess until checkmate or my meeting, whichever comes first.",
                     "Play chess until checkmate. Earlier if possible.",
                     "Play chess and castle sooner when it is safe, then stop after move ten",
                     "Play chess and castle earlier if possible, but stop when I get back.",
                     "Play chess and develop my knights earlier if possible. Give control back to me after move three.",
                     "Play a full game of chess, develop your knights earlier if possible, but stop after move 5"):
            self.assertFalse(horizon.chess(goal, None, []), goal)
        for goal in ("Play a full game of chess against the computer, but develop your knights earlier if possible",
                     "Play chess and castle sooner when it is safe.",
                     "Play a full game of chess against the computer. Don’t coach me.",
                     "Play a full game of chess, but don’t play the game too aggressively",
                     "Play a full game of chess against my coach",
                     "Play chess until we win or lose, whichever comes first",
                     "Play a full game of chess and show me the best move"):
            self.assertTrue(horizon.chess(goal, None, []), goal)
        goal = "Play chess with me to win. I am White and you are Black."
        self.assertTrue(horizon.chess(goal, None, []))
        self.assertEqual(horizon.ending("Black won", goal, [])[0], "done")
        self.assertEqual(horizon.ending("White won", goal, [])[0], "fail")
        self.assertEqual(horizon.ending("White won", "Play chess with me to win. I am White.", ["user: You are White"])[0], "unverified")
        self.assertEqual(horizon.ending("White won", "Play chess to win. I am White.", [])[0], "done")
        self.assertEqual(horizon.ending("Black won", "Play chess as White to win. I'm White and you're Black.", [])[0], "unverified")

    def test_only_terminal_alternatives_can_take_a_final_report(self):
        for goal in ("Play chess until we win or lose, whichever happens first. Then report the final score.",
                     "Play chess until we win, or until we lose",
                     "Play chess until we win or until we lose",
                     "Play chess until we win or until we lose, whichever comes first. Tell me the result.",
                     "Play chess and tell me who won when I get back",
                     "Play chess until we win or lose, whichever comes first, then show me the result.",
                     "Play chess and give control back after checkmate. Tell me who won."):
            self.assertTrue(horizon.chess(goal, None, []), goal)
        for goal in ("Play chess until we win or lose or I come back, whichever comes first. Tell me who won.",
                     "Play chess when I get back and tell me who won.",
                     "Play chess when we're back. Tell me who won.",
                     "Play chess while I'm away and tell me who won when I get back.",
                     "Play chess when I leave and finish by the time I get back.",
                     "Play chess until we win or until we lose, or I come back.",
                     "Play chess till you win or till you draw, or upon my return.",
                     "Play chess until we win, or until we lose a rook.",
                     "Play chess. Don't coach me. Report the score and start a rematch.",
                     "Play chess until the end, then start a rematch.",
                     "Play chess for one move, but don't start a rematch.",
                     "Play chess until the end, but don't start a rematch until I ask.",
                     "Play chess. Tell me who won and the final score. Be careful and stop if I return.",
                     "Play chess. Don't coach me. Try not to play the game. Tell me who won.",
                     "Play chess and explain your best move, but stop if I return. Don’t coach me.",
                     "Play chess until we win or until I get back.",
                     "Play chess until we win or until we lose, or after move five.",
                     "Play chess until we win or until you lose.",
                     "Play chess until I come back and tell me who won when I get back.",
                     "Play chess and tell me who won when I get back, but stop before move four.",
                     "Play chess while I’m away or until we win or lose, whichever comes first.",
                     "Play chess until we win or lose, whichever comes first. Tell me who won, but stop if I come back.",
                     "Play chess until we win or lose, whichever comes first. Tell me who won or stop after move five.",
                     "Play chess until we win or lose, whichever comes first. Tell me who won and play again.",
                     "Play chess until we win or lose, whichever comes first. But earlier if my queen falls."):
            self.assertFalse(horizon.chess(goal, None, []), goal)
        for goal in ("Play chess until you win or draw whichever comes first.",
                     "Play chess. Win or draw. Don't coach me.",
                     "Play chess until we win or until we draw.",
                     "Play chess and win or draw. Don’t coach me.",
                     "Play chess and win or draw. Tell me who won. Don't coach me.",
                     "Play chess till we win or draw, whichever comes first",
                     "Play chess until we win or draw, whichever happens first.",
                     "Play chess until you win or draw, whichever comes first. Please tell me the winner.",
                     "Play chess and win or draw. Tell me who won."):
            self.assertTrue(horizon.chess(goal, None, []), goal)
            self.assertEqual(horizon.ending("Stalemate", goal, [])[0], "done", goal)
            self.assertEqual(horizon.ending("You lost", goal, [])[0], "fail", goal)

    def test_chess_owner_approval_stops_before_the_first_square(self):
        self.enterContext(patch.object(pilot.pc, "covers", return_value=False))
        self.enterContext(patch.object(pilot.gaming, "closed", return_value=None))
        for goal in ("Play chess. Let me approve each move.",
                     "Click Square g1, but let me confirm every move.",
                     "Play chess without asking, but allow me to approve each turn."):
            with self.subTest(goal=goal):
                w = Stage(True)
                w.title = "Chess practice"
                p, d = planner(w, lambda _: play(w))
                self.assertIsNone(p.run(goal, w, pilot.LOCAL_TURNS, d, quick=True))
                result = p.run(goal, w, pilot.LOCAL_TURNS, d)
                self.assertEqual((result["status"], result["steps"], w.did, p.brain.prompts), ("ask", [], [], []))

    def test_chess_owner_approval_needs_a_move_request_outside_quotes(self):
        board = Fake(title="Chess practice")
        for clause in ("Let me approve each move.", "Let me confirm every move.", "Let me approve all moves.",
                       "I want to approve all your moves.", "Allow me to approve your next move."):
            self.assertTrue(horizon.requires_approval(clause, board), clause)
            self.assertFalse(horizon.requires_approval(clause, Fake(title="Music")), clause)
            self.assertFalse(horizon.chess("Play chess. " + clause, board, []), clause)
        for goal in ('Type "Play chess. Let me approve each move."',
                     'Play chess. Write “Let me approve each move.”',
                     "Play chess. Don't ask before every move.",
                     "Play chess without my approval.", "Let me approve each file transfer."):
            self.assertFalse(horizon.requires_approval(goal, board), goal)

    def test_chess_consent_overrides_the_whole_game(self):
        for instruction in ("Ask each turn.", "Ask me each turn.", "Ask before every move.",
                            "Only move when I say so.", "Don't play without my permission.",
                            "Wait for my approval before playing.", "Make your moves once I confirm.",
                            "Only play when I say “yes”.", "Show me the best move and play it every turn, but ask first."):
            goal = "Play a full game of chess. " + instruction
            self.assertTrue(horizon.requires_approval(goal), goal)
            self.assertFalse(horizon.chess(goal, None, []), goal)
        for goal in ("Play chess until I ask you to stop.", 'Play chess until I say "stop".',
                     "Play a full game of chess without asking me first."):
            self.assertFalse(horizon.requires_approval(goal), goal)
            self.assertTrue(horizon.chess(goal, None, []), goal)
        self.assertTrue(horizon.requires_approval("Play chess without asking, but ask before moving."))

    def test_chess_consent_uses_board_context_only_for_game_commands(self):
        board = Fake(title="Board", url="https://lichess.org/game")
        for goal in ("Ask each turn.", "Only move when I say so.", "Don't play it without asking me first.",
                     "Don't play without my permission.", "Ask before moving.", 'Only play when I say "yes".'):
            self.assertTrue(horizon.requires_approval(goal, board), goal)
            self.assertTrue(horizon.requires_approval(goal, Fake(app="Chess.exe", title="Board")), goal)
            self.assertFalse(horizon.requires_approval(goal, Fake(title="Music")), goal)
        self.assertTrue(horizon.requires_approval("Finish this game. Ask me each turn.", None, ["user: play chess"]))
        for goal in ("Ask me before playing a song.", "Ask me before turning up the volume.", "Ask before moving the window.",
                     "Move the window when I say so.", "Ask me about chess.", 'Type "Play chess. Ask each turn."'):
            self.assertFalse(horizon.requires_approval(goal, board), goal)

    def test_chess_consent_suggestion_and_ambiguous_replies(self):
        goal = "Show me the best chess move, but ask before playing it."
        self.assertTrue(horizon.requires_approval(goal))
        self.assertTrue(horizon.wants_suggestion(goal))
        self.assertFalse(horizon.wants_suggestion("Don't show me the best move. Ask me first."))
        self.assertFalse(horizon.wants_suggestion("Show me your best move when I return."))
        self.assertFalse(horizon.chess("Play chess. Show me the best chess move, then play it.", None, []))
        for goal in ("Yes please", "Go ahead", "Play", "I approve.", "Play it now", "Please play it",
                     "Yes, please play it.", "Play the move", "Make that move now", "Go ahead and play the move, please."):
            self.assertTrue(horizon.advice_reply(goal), goal)
        for goal in ("Please play the song now", "Play e2e4", "Stop", "Type 'play it now'", "Play chess until I say stop."):
            self.assertFalse(horizon.advice_reply(goal), goal)

    def test_advice_followed_by_playing_the_move_is_not_a_recap(self):
        for goal in ("Play chess, show me the best move, and only then play it.",
                     "Play chess, show me the winning move, then just play it.",
                     "Play chess, explain your best move, then play only that move.",
                     "Play chess. Explain your best move, then play only that one.",
                     "Play chess, explain your best move, then execute it.",
                     "Play chess. Recommend the best move and play it.",
                     "Play chess, describe your best moves, then just play them."):
            self.assertIsNone(horizon.match(goal, Stage(True), []), goal)
            self.assertEqual(horizon.game_reports(goal), (set(), set()), goal)
        for goal in ("Play chess until the end, show me the best move, then just play it safe.",
                     "Play a full game of chess and use the Sicilian Defense for the opening. Explain your best move.",
                     "Play a full game of chess. Open with e4. Explain your best move when I get back."):
            self.assertTrue(horizon.match(goal, Stage(True), []).recap, goal)

    def test_advice_for_each_turn_does_not_end_the_game_or_request_a_recap(self):
        for goal in ("Play a full game of chess. Recommend the best move and play it every turn.",
                     "Play a full game of chess. Show me the best move and play it each turn.",
                     "Play a full game of chess. Don’t show me the best move, just play it.",
                     "Play a full game of chess. Don’t recommend the best move, just play it."):
            self.assertIsNotNone(horizon.match(goal, Stage(True), []), goal)
            self.assertEqual(horizon.game_reports(goal), (set(), set()), goal)
        for goal in ("Don’t play a full game of chess. Recommend the best move and play it every turn.",
                     "Don’t recommend the best move and play chess.",
                     "Play a full game of chess. Don’t show me the best move. Don’t play it.",
                     "Play a full game of chess. Recommend the best move and play it every turn, but stop after five moves."):
            self.assertIsNone(horizon.match(goal, Stage(True), []), goal)

    def test_report_timing_does_not_change_the_scope_of_play(self):
        for goal in ("Play chess, show me the best move, then play it",
                     "Play chess and show me the best move, then play the move. Tell me who won.",
                     "Play chess. Explain your best move. Make that move.",
                     "Play chess. Tell me who won. Stop after five moves. Report the score when I return.",
                     "Play chess until I get back. Report the score when I get back. Be careful.",
                     "Play chess and tell me who won when I return, but stop if I ask.",
                     "Play chess until the end, then start another match.",
                     "Play chess. Report the score when I return. Play again."):
            self.assertIsNone(horizon.match(goal, Stage(True), []), goal)
        for goal in ("Play chess, show me the best move, then play it",
                     "Play chess. Don’t tell me who won. Don't report the score when I return.",
                     "Play chess. Report the score of yesterday's game. Be careful.",
                     'Type "tell me who won when I return".'):
            self.assertEqual(horizon.game_reports(goal), (set(), set()), goal)
        for goal, now, later in (
                ("Play chess. Report the result. Be careful. Explain your best move when I get back.", {"result"}, {"recap"}),
                ("Play chess. Report the score upon my return. Explain your best move.", {"recap"}, {"score"}),
                ("Play chess and tell me who won now, then report the score when I get back. Be careful.", {"winner"}, {"score"}),
                ("Play chess. Report the score when I get back. Be careful. Tell me who won.", {"winner"}, {"score"}),
                ("Play chess. Explain your best move when I return. Keep the king safe.", set(), {"recap"}),
                ("Play chess. Tell me who won, and the final score, when I get back.", set(), {"winner", "score"})):
            self.assertTrue(horizon.match(goal, Stage(True), []).recap, goal)
            self.assertEqual(horizon.game_reports(goal), (now, later), goal)

    def report_on_board(self, task, score, status):
        w = Stage(True)
        w.mark("Your turn")
        def click(row):
            w.did.append(row["label"])
            w.mark(score)
        w.click = click
        p, d = planner(w, lambda t: [dict(do="click", id=1), dict(do="click", id=2)])
        p.brain.max_calls = 1
        r = p.run(task, w, pilot.LOCAL_TURNS, d)
        self.assertEqual((r["status"], len(w.did), r["calls"]), (status, 1, 1), (task, score))
        return r

    def test_plain_game_checks_the_result_before_the_next_queued_square(self):
        for first, expected, squares in (("Black won by checkmate", "fail", ["Square b1"]),
                                         ("White won", "done", ["Square b1"]),
                                         ("Checkmate in 3", "done", ["Square b1", "Square c3"])):
            with self.subTest(first=first):
                w = Stage(True)
                w.mark("Your turn")
                def click(row):
                    w.did.append(row["label"])
                    w.mark(first if len(w.did) == 1 else "White won")
                def plan(text):
                    if w.did:
                        return [dict(do="fail", say="Asked again after the result.")]
                    return [dict(do="click", id=1), dict(do="click", id=2), dict(do="look")]
                w.click = click
                p, d = planner(w, plan)
                r = p.run(GAME, w, pilot.LOCAL_TURNS, d)
                self.assertEqual((w.did, len(p.brain.prompts)), (squares, 1))
                self.assertEqual((r["status"], r.get("proof")),
                                 (expected, [dict(shows=first if len(squares) == 1 else "White won")]))

    def test_a_new_hint_cannot_hide_a_delayed_result_or_changed_destination(self):
        for change in ("result", "target", "already replaced", "stop"):
            with self.subTest(change=change):
                w = Stage(True)
                w.mark("Your turn")
                def click(row):
                    w.did.append(row["label"])
                    w.mark("Checkmate in 3")
                    if change == "already replaced":
                        w.rows[2]["label"] = "Square h8"
                    reads = []
                    def read():
                        reads.append(True)
                        if len(reads) == 2:
                            if change == "target":
                                w.rows[2]["label"] = "Square h8"
                            elif change == "stop":
                                p.halted = True
                            elif change == "result":
                                w.mark("White won")
                        return w
                    w.read = read
                w.click = click
                p, d = planner(w, lambda _: [dict(do="fail", say="Board changed")] if w.did else [
                    dict(do="click", id=1), dict(do="click", id=2)])
                r = p.run(GAME, w, pilot.LOCAL_TURNS, d)
                self.assertEqual(w.did, ["Square b1"])
                if change in ("stop", "result"):
                    self.assertEqual(r["status"], "done" if change == "result" else "stopped")

    def test_the_fourth_move_is_checked_after_the_square_is_highlighted(self):
        for side, change, status in (("White", "White won by checkmate", "done"),
                                     ("White", "Black won by checkmate", "fail"),
                                     ("Black", "Black won by checkmate", "done"),
                                     ("White", "replaced", None), ("White", "stop", "stopped"),
                                     ("White", "unchanged", "done")):
            with self.subTest(side=side, change=change), patch.object(pilot, "time", PageClock()):
                w, highlighted = Stage(True), []
                w.mark("Your turn")
                def outline(row, **kw):
                    if len(w.did) != 6 or kw.get("hold"):
                        return
                    highlighted.append(row["label"])
                    if change == "stop":
                        p.halted = True
                    elif change == "replaced":
                        row["label"] = "Square h8"     # same page, same control number
                    elif change != "unchanged":
                        w.mark(change)
                def plan(text):
                    if change == "replaced" and highlighted:
                        return [dict(do="ask", say="Which square?")]
                    return play(w)
                p, d = planner(w, plan)
                p.touch = outline
                p.brain.max_calls = len(PLAY)
                result = p.run(GAME.replace("White", side), w, pilot.LOCAL_TURNS, d)
                self.assertEqual(highlighted, ["Square b1"])
                expected = PLAY if change == "unchanged" else PLAY[:6]
                self.assertEqual(w.did, ["Square " + square for square in expected])
                if change == "replaced":
                    self.assertIn(result["status"], ("ask", "unverified", "unproven", "stopped"))
                else:
                    self.assertEqual(result["status"], status)
                if change in ("replaced", "stop"):
                    self.assertNotIn("proof", result)
                else:
                    score = "White won by checkmate" if change == "unchanged" else change
                    self.assertEqual(result.get("proof"), [dict(shows=score)])
                    self.assertEqual(len(p.brain.prompts), len(PLAY) if change == "unchanged" else 7)

    def test_square_highlight_rechecks_turn_but_ignores_a_clock_tick(self):
        mate = "White won by checkmate"
        for role, label, after in (("Button", "Square b1", "Your turn: 09:30"),
                                   ("Button", "Square b1", "09:31"),
                                   ("Button", "b1", mate),
                                   ("Hyperlink", "Square b1", mate)):
            with self.subTest(role=role, label=label, after=after), patch.object(pilot, "time", PageClock()):
                w, highlighted = Stage(True), []
                w.mark("Your turn")
                w.rows[w.buttons.index("b1") + 1].update(role=role, label=label)
                status = w.rows[len(w.rows)]
                def plan(text):
                    # Stage replaces the move list on each click. Keep the clock
                    # beside the same six moves throughout the highlight.
                    status["value"] = "Your turn: 09:31" if len(w.did) == 6 else ""
                    return play(w)
                def outline(row, **kw):
                    if len(w.did) == 6 and not kw.get("hold"):
                        highlighted.append(row["label"])
                        status["value"] = after
                p, d = planner(w, plan)
                p.touch = outline
                p.brain.max_calls = len(PLAY)
                result = p.run(GAME, w, pilot.LOCAL_TURNS, d)
                self.assertEqual(highlighted, [label])
                expected = PLAY if after.startswith("Your turn") else PLAY[:6]
                self.assertEqual(w.did, ["Square " + square for square in expected])
                if after == "09:31":
                    self.assertEqual(result["status"], "unverified")
                    self.assertNotIn("proof", result)
                else:
                    self.assertEqual(result["status"], "done")
                    self.assertEqual(result.get("proof"), [dict(shows=mate)])

    def test_chess_drag_rechecks_both_squares_after_preparation(self):
        import strokes
        mate = "White won by checkmate"
        for change in ("unchanged", "mate", "source", "target", "stop", "dialog", "overlap",
                       "window during prep", "window during planning", "control during planning"):
            with self.subTest(change=change), patch.object(pilot, "time", PageClock()):
                w = rig.Native(*(dict(label="Square " + x) for x in PLAY[:4]),
                               dict(role="Text", label="Your turn"), title="Chess", app="practice.exe", url="")
                w.rows[4]["runtime_id"] = (1, 4)
                if change == "overlap":
                    # Both reads agree, but the second move has two possible sources.
                    w.rows[6] = dict(w.rows[3], id=6, label="Square h8")
                def replace_window():
                    # Even the visible controls, PID and window number look the same.
                    p.window = rig.Native(*w.body, title=w.title, app=w.app, url=w.url, at=dict(w.at))
                    p.window.hands = w.hands
                moves = iter(((1, 2), (3, 4)))
                def plan(text):
                    if pair := next(moves, None):
                        if pair == (3, 4):
                            if change == "window during planning":
                                replace_window()
                            elif change == "control during planning":
                                w.rows[4]["runtime_id"] = (1, 9)
                        return [{"do": "drag", "from": pair[0], "to": pair[1]}, dict(do="look")]
                    return [dict(do="ask", say="Which move?")]
                p, d = planner(w, plan)
                prepared, sent = [], []
                def prepare(window, start, end):
                    prepared.append((start, end))
                    if len(prepared) == 2:
                        if change == "stop":
                            p.halted = True
                        elif change == "mate":
                            w.rows[5]["label"] = mate
                        elif change == "dialog":
                            w.rows[6] = dict(w.rows[3], id=6, role="Window", label="Confirm", at=(0, 110, 200, 200))
                            w.rows[7] = dict(w.rows[4], id=7, label="OK", runtime_id=(1, 7))
                        elif change == "window during prep":
                            replace_window()
                        elif change in ("source", "target"):
                            i = 3 if change == "source" else 4
                            w.rows[i]["label"], w.rows[1]["label"] = w.rows[1]["label"], w.rows[i]["label"]
                def dispatch(action, **kw):
                    sent.append((action, (kw["from_x"], kw["from_y"]), (kw["to_x"], kw["to_y"])))
                    w.rows[5]["label"] = "Move e2 e4\nYour turn" if len(sent) == 1 else mate
                    return dict(ok=True)
                # Exercise the real host step and drag resolution. No warmup,
                # window queries, screenshots, held keys or native driver.
                part = object.__new__(strokes.Strokes)
                part.host = p.host = Fake(addons={"strokes": part}, owner=lambda do: part if do == "drag" else None,
                                          terppilot=p, stop=Mock())
                part.asked, part.unchanged = prepare, lambda window: lambda: False
                part.rect = lambda window: Fake(left=0, top=0)
                w.hands = Fake(call=dispatch)
                p.brain.max_calls = 3
                with patch.object(strokes, "kind", return_value=""), patch.object(strokes, "k", Mock()), \
                     patch.object(strokes.gaming, "closed", return_value=None), patch.object(strokes.held, "let_go"):
                    result = p.run(GAME, w, pilot.LOCAL_TURNS, d)
                pairs = [(w.point(w.rows[i]), w.point(w.rows[i + 1])) for i in (1, 3)]
                if change.endswith("during planning") or change == "overlap":
                    # The planner can reject these before asking Strokes to prepare.
                    self.assertIn(prepared, (pairs[:1], pairs), result)
                    self.assertGreaterEqual(len(p.brain.prompts), 2)
                else:
                    self.assertEqual(prepared, pairs, result)
                self.assertEqual(sent, [("drag", *pair) for pair in (pairs if change == "unchanged" else pairs[:1])])
                self.assertFalse(w.did)
                if change in ("unchanged", "mate"):
                    self.assertEqual(result["status"], "done", result)
                    self.assertEqual(result.get("proof"), [dict(shows=mate)])
                else:
                    if change.startswith("window during"):
                        self.assertIn(result["status"], ("stopped", "unverified"))
                    else:
                        self.assertIn(result["status"], ("stopped",) if change == "stop" else ("unverified", "ask"))
                    self.assertNotIn("proof", result)

    def test_stop_on_result_confirmation_cancels_the_queued_square(self):
        for goal in (GAME, GAME + " Tell me who won."):
            with self.subTest(goal=goal):
                w, reads = Stage(True), []
                w.mark("Your turn")
                def click(row):
                    w.did.append(row["label"])
                    w.mark("White won")
                def read():
                    if w.did:
                        reads.append(w.words)
                        if len(reads) == 2:  # Stop during the independent confirmation.
                            p.halted = True
                    return w
                w.click, w.read = click, read
                p, d = planner(w, lambda t: [dict(do="click", id=1), dict(do="click", id=2), dict(do="look")])
                p.brain.max_calls = 1
                r = p.run(goal, w, pilot.LOCAL_TURNS, d)
                self.assertEqual(reads, ["White won", "White won"])
                self.assertEqual((r["status"], w.did, len(p.brain.prompts)), ("stopped", ["Square b1"], 1))
                self.assertNotIn("proof", r)

    def test_winner_report_stops_queued_play_on_a_verified_board_result(self):
        goal = "Play chess until we win or lose, whichever comes first. Tell me who won."
        for task, score, status, report in (
                (goal, "Black won", "done", "Black won"), (goal, "Checkmate. Black won", "done", "Black won"),
                (goal, "1-0", "done", "White won"), (goal, "Game over", "unverified", "can't tell who won"),
                (goal, "Checkmate", "unverified", "can't tell who won"),
                ("Play chess. Tell me the final score", "Game over", "unverified", "can't confirm the final score"),
                ("Play chess until the end, but don’t start a rematch", "Game over", "done", "Game over"),
                ("Play chess until the end. Don't play again.", "Game over", "done", "Game over"),
                ("Play chess until the end. Never play another game.", "Black won", "done", "Black won"),
                ("Play chess. Tell me who won and the final score. Be careful.", "1-0", "done", "White won 1-0"),
                ("Play chess. Tell me who won and the final score. Be careful.", "White won", "unverified", "final score"),
                ("Play chess until we win or until we draw and tell me the final score", "½-½", "done", "½-½"),
                ("Play chess until we win or until we draw and tell me the final score", "Game drawn", "unverified", "final score"),
                ("Play chess. Report the final score.", "White won\nScore: 1-0", "done", "White won 1-0"),
                ("Play chess. Tell me who won.", "Game over", "unverified", "can't tell who won"),
                ("Play chess and tell me who won, and the final score. Don’t coach me.", "White won", "unverified", "final score"),
                ("Play chess. Tell me the final score. Tell me who won.", "Stalemate\n1/2-1/2", "done", "1/2-1/2"),
                ("Play chess and tell me who won", "Game over: Checkmate\nWhite won.", "done", "White won")):
            r = self.report_on_board(task, score, status)
            if status == "done":
                self.assertEqual(r["proof"], [dict(shows=score.splitlines()[-1])])
            self.assertIn(report, r["say"])
            self.assertFalse(r.get("on_return"))
            self.assertNotIn("rank", r["say"])
        self.assertEqual(horizon.ending("You lost", goal, [])[0], "done")
        self.assertEqual(horizon.ending("Game over", goal, [])[0], "unverified")

    def test_follow_up_is_never_guessed_or_taken_out_of_a_condition(self):
        w = Stage(True)
        for goal in ('Type "Play chess, tell me who won, then open Notepad" into Notes',
                     "Play chess. Let me approve each move. Tell me who won, then open Notepad.",
                     "Play chess. Tell me who won when I'm back, then open Notepad.",
                     "Play chess, tell me who won, then tell me the score.",
                     "Play chess, tell me who won, then play again."):
            self.assertIsNone(horizon.after_report(goal, w, ()), goal)
        for tail in ("if I win", "when I get back", "after I return", "unless White won"):
            task = "Play chess, tell me who won, then open Notepad " + tail
            r = self.report_on_board(task, "White won", "unproven")
            self.assertIn("White won", r["say"])
            self.assertIn("separate", r["say"])

    def test_after_report_checks_the_fresh_browser_page(self):
        for mode in ("unread", "period", "semicolon", "stop", "window", "tab", "url", "no read"):
            with self.subTest(mode=mode):
                w, note, opened, reads = Stage(True), Stage(), [], []
                w.tabs = [dict(id=7, selected=True)]
                w.mark("White to move")
                def click(row):
                    w.did.append(row["label"])
                    w.mark("White won")
                w.click = click
                p, d = planner(w, lambda _: [dict(do="click", id=1), dict(do="click", id=2)])
                p.brain.max_calls = 1
                d.has = d.titled = lambda name: name.lower() == "notepad"
                d.open = lambda name: opened.append(name.lower()) or note
                def current():
                    if opened or not w.did:
                        return note if opened else w
                    page = Stage(True)
                    page.at = dict(w.at, window_id=90002) if mode == "window" else w.at.copy()
                    page.url, page.tabs = "", []
                    def read():
                        reads.append(True)
                        if mode == "no read":
                            raise pilot.Stop("unavailable")
                        if mode == "stop":
                            p.halted = True
                        page.url = w.url + ("/next" if mode == "url" else "")
                        page.tabs = [dict(id=3 if mode == "tab" else 7, selected=True)]
                        return page
                    page.read = read
                    return page
                d.current = current
                sep = {"period": ". Then", "semicolon": "; then"}.get(mode, ", then")
                r = p.run("Play chess, tell me who won" + sep + " open Notepad.", w, pilot.LOCAL_TURNS, d)
                self.assertEqual(len(w.did), 1)
                if mode in ("unread", "period", "semicolon"):
                    self.assertEqual((r["status"], opened), ("done", ["notepad"]), r)
                    self.assertIn("White won", r["say"])
                else:
                    self.assertEqual((r["status"], opened), ("stopped", []), r)
                self.assertEqual(bool(reads), mode != "window")

    def test_last_square_waits_for_the_result_to_paint(self):
        for next_id in (1, 2):
            with self.subTest(queued=next_id):
                w, reads = Stage(True), []
                w.mark("Move 4. Your turn. Selected h5.")
                def click(row):
                    w.did.append(row["label"])
                    def read():
                        # The board accepted the move. Chrome still returns
                        # the selected source once before painting the score.
                        reads.append(True)
                        if len(reads) >= 2:
                            w.mark("White won by checkmate")
                        return w
                    w.read = read
                w.click = click
                p, d = planner(w, lambda _: [dict(do="click", id=1), dict(do="click", id=next_id)])
                p.brain.max_calls = 1
                r = p.run("Play chess and tell me who won", w, pilot.LOCAL_TURNS, d)
                self.assertEqual((len(w.did), r["calls"], r["status"]), (1, 1, "done"))
                self.assertEqual(r["proof"], [dict(shows="White won by checkmate")])

    def test_winner_then_open_discards_every_queued_move(self):
        for ending in ("queued", "look", "lost", "stop", "changed", "fault"):
            with self.subTest(ending=ending):
                w, note, opened = Stage(True), Stage(), []
                note.url = ""
                w.mark("White to move")
                def click(row):
                    w.did.append(row["label"])
                    w.mark("Black won" if ending == "lost" else "White won")
                w.click = click
                prompts = []
                def plan(prompt):
                    prompts.append(str(prompt))
                    return [dict(do="click", id=1), dict(do="look") if ending == "look" else dict(do="click", id=2)]
                p, d = planner(w, plan)
                p.brain.max_calls = 1
                def launch(name):
                    opened.append(name.lower())
                    if ending == "fault":
                        raise pilot.Stop("Notepad could not open.")
                    return note
                d.open = launch
                d.has = d.titled = lambda name: name.casefold() == "notepad"
                d.current = lambda: note if opened or ending == "changed" and w.did else w
                if ending == "stop":
                    drop = p.drop
                    def cancel():
                        p.halted = True
                        return drop()
                    p.drop = cancel
                goal = "Play chess, tell me who won, then open Notepad."
                if ending == "lost":
                    goal = "Play chess and win as White, tell me who won, then open Notepad."
                r = p.run(goal, w, pilot.LOCAL_TURNS, d)
                self.assertEqual(len(w.did), 1, r)
                if ending in ("stop", "changed"):
                    self.assertFalse(opened)
                    self.assertEqual(r["status"], "stopped")
                elif ending == "lost":
                    self.assertFalse(opened)
                    self.assertEqual(r["status"], "fail")
                    self.assertIn("Black won", r["say"])
                    self.assertIn("separate", r["say"])
                else:
                    self.assertEqual(opened, ["notepad"], r)
                    self.assertIn("White won", r["say"])
                    self.assertEqual(r["calls"], 1)
                    if ending == "fault":
                        self.assertNotEqual(r["status"], "done")
                    else:
                        self.assertEqual(r["status"], "done")
                        self.assertEqual([s["do"] for s in r["steps"]], ["click", "open"])
                self.assertNotIn("Notepad", prompts[0])

    def test_deferred_loss_still_has_a_private_result(self):
        task = "Play chess and win as White. Tell me who won when I get back."
        r = self.report_on_board(task, "Black won", "fail")
        self.assertEqual(r["say"], horizon.REPORT_READY)
        self.assertNotIn("proof", r)
        self.assertIn("Black won", r.get("on_return", ""))

    def test_only_the_requested_part_of_a_report_waits_for_return(self):
        for task, score, status, report in (
                ("Play chess. Report the final score upon my return.", "White won\nScore: 1-0", "done", "White won 1-0"),
                ("Play chess. Tell me who won as soon as we're back.", "Game over", "unverified", "can't tell who won"),
                ("Play chess and tell me who won, and the final score when I get back. Don’t coach me.", "White won", "unverified", "final score"),
                ("Play chess and tell me who won when I get back", "Game over: Checkmate\nWhite won.", "done", "White won")):
            r = self.report_on_board(task, score, status)
            self.assertEqual(r["say"], "Chess report ready. Say “I’m back”.")
            self.assertIn(report, r["on_return"])
            self.assertNotIn("rank", r["on_return"])
            evidence = horizon.outcome(score.splitlines()[-1])
            self.assertEqual(horizon.ending(evidence, task, []), (status, r["on_return"]))
        for task, now, later in (
                ("Play chess, tell me who won. Report the score when I get back.", "Black won", "0-1"),
                ("Play chess. Report the score. Tell me who won when I get back.", "0-1", "Black won")):
            r = self.report_on_board(task, "Game over\n0-1", "done")
            self.assertIn(now, r["say"])
            self.assertNotIn(later, r["say"])
            self.assertIn(later, r["on_return"])
            self.assertNotIn(now, r["on_return"])

    def test_timed_analysis_does_not_make_a_private_result_public(self):
        task = "Play chess. Tell me who won when I return. Analyze the position at noon."
        r = self.report_on_board(task, "Game over\n0-1", "unproven")
        self.assertEqual(r["say"], horizon.REPORT_READY)
        self.assertNotIn("proof", r)
        self.assertIn("Black won", r["on_return"])
        self.assertIn("couldn't schedule the requested analysis", r["on_return"])

    def test_a_split_report_does_not_disclose_the_other_part(self):
        task = "Play chess. Report the result. Explain your best move when I return."
        status, now, later = horizon.report_match("Black won", task, [], "2...Qh4#")
        self.assertEqual(status, "done")
        self.assertIn("Black won", now)
        self.assertNotIn("Qh4", now)
        self.assertIn("2...Qh4#", later)
        self.assertNotIn("Black won", later)
        task = "Play chess. Tell me who won. Report the score when I return."
        status, now, later = horizon.report_match("White won", task, [])
        self.assertEqual(status, "unverified")
        self.assertIn("White won", now)
        self.assertNotIn("score", now)
        self.assertIn("can't confirm the final score", later)
        self.assertNotIn("White", later)
        status, now, later = horizon.report_match(None, task, [])
        self.assertEqual(status, "unverified")
        self.assertIn("can't tell who won", now)
        self.assertNotIn("score", now)
        self.assertEqual(later, "I can't confirm the final score.")
        self.assertEqual(horizon.report_match("White won", "Play chess", []), ("done", "The board shows White won.", ""))

    def test_equivalent_live_scores_stop_before_the_queued_square(self):
        for task, lines, status, proof in (
                (GAME, "1-0\nScore: 1-0", "done", "1-0"),
                (GAME, "Final score: 0-1\n0-1", "fail", "0-1"),
                ("Play chess. Report the final score.", "Score: ½-½\n1/2-1/2", "done", "1/2-1/2"),
                (GAME, "Score: 1-0\nFinal score: 1-0", "done", "Score: 1-0"),
                (GAME, "1-0\nScore: 0-1", "unverified", None),
                (GAME, "1-0\nScore: 1-0\nGame over: Black won", "unverified", None),
                (GAME, "1-0 by timeout\nScore: 1-0 by resignation", "unverified", None),
                (GAME, "1-0\nScore: 1-0\n½-½", "unverified", None)):
            with self.subTest(lines=lines):
                r = self.report_on_board(task, lines, status)
                self.assertEqual(r.get("proof"), [dict(shows=proof)] if proof else None)

    def test_numeric_draw_keeps_the_confirmed_reason(self):
        scores = "Score: ½-½\n1/2-1/2"
        for wanted, reason, status in (
                ("stalemate", "Draw by stalemate", "done"),
                ("repetition", "Draw by repetition", "done"),
                ("stalemate", "Draw by agreement", "fail"),
                ("stalemate", "Draw by stalemate\nDraw by agreement", "unverified")):
            with self.subTest(wanted=wanted, reason=reason):
                goal = "Play chess and win or draw by " + wanted + ". Tell me the final score."
                r = self.report_on_board(goal, reason + "\n" + scores, status)
                if status == "unverified":
                    self.assertNotIn("proof", r)
                else:
                    self.assertEqual(r["proof"], [dict(shows="1/2-1/2")])
                    self.assertIn("1/2-1/2", r["say"])

    def test_draw_reason_must_survive_the_confirmation_read(self):
        goal = "Play chess and win or draw by stalemate"
        for first, second in (("", "Stalemate"), ("Stalemate", ""), ("Draw by agreement", "Stalemate")):
            with self.subTest(first=first, second=second):
                w, reads = Stage(True), []
                w.mark("Your turn")
                def read():
                    if w.did:
                        reads.append(first if not reads else second)
                        w.mark("1/2-1/2\n" + reads[-1])
                    return w
                w.read = read
                p, d = planner(w, lambda _: [dict(do="click", id=1), dict(do="click", id=2)])
                p.brain.max_calls = 1
                r = p.run(goal, w, pilot.LOCAL_TURNS, d)
                self.assertEqual((reads, w.did), ([first, second], ["Square b1"]))
                self.assertEqual(r["status"], "unverified")
                self.assertNotIn("proof", r)

    def test_a_numeric_score_cannot_override_a_loss(self):
        goal = "Win this chess game as White and tell me the final score"
        for label, score in (("You lost", "1-0"), ("You resigned", "1-0"), ("Your opponent won", "1-0"),
                             ("White resigned", "1-0"), ("You won", "0-1"), ("Black won", "1-0"),
                             ("Checkmate", "½-½"), ("Game over: Checkmate", "White won by timeout")):
            w = Stage(True)
            w.mark("Your turn")
            game = horizon.match(goal, w, [])
            w.mark(label + "\n" + score)
            self.assertEqual(game.terminal(w, True), "", label)
            self.assertFalse(game.result(dict(proof=[dict(shows=score)]), w), label)
        for label, score, expected in (("You won", "1-0", "done"), ("You lost", "0-1", "fail")):
            w = Stage(True)
            w.mark("Your turn")
            game = horizon.match(goal, w, [])
            w.mark(label + "\n" + score)
            self.assertEqual(game.terminal(w, True), score)
            proof = game.result(dict(proof=[dict(shows=score)]), w)
            self.assertEqual(horizon.ending(proof, goal, [])[0], expected)
        w.mark("Your turn\nScore: ½-½")
        game = horizon.match(goal, w, [])
        w.mark("1/2-1/2")
        self.assertIsNone(game.terminal(w, True))
        self.assertFalse(game.result(dict(proof=[dict(shows="1/2-1/2")]), w))

    def test_a_postgame_explanation_is_not_a_coaching_session(self):
        for goal in ("Play chess. Tell me who won. Explain your best move.",
                     "Play chess and explain your best move. Don’t coach me.",
                     "Play chess but try not to play the game too aggressively. Explain your best move. Don't coach us."):
            self.assertTrue(horizon.match(goal, Stage(True), []).recap, goal)
            status, say = horizon.ending("Black won", goal, [])
            self.assertEqual(status, "done")
            self.assertIn("couldn't verify the final move", say)

    def test_checkmate_heading_cannot_prove_a_stale_distant_or_contradictory_winner(self):
        for mode in ("same", "old", "elsewhere", "conflict", "draw"):
            w = Stage(True)
            w.mark("Your turn")
            row = w.rows[len(w.rows) - 1]
            row.update(role="Text", label="White won" if mode == "old" else "")
            game = horizon.match("Play chess. Tell me who won.", w, [])
            w.mark("Game over: Checkmate")
            row.update(label={"conflict": "White won\nBlack won", "draw": "Game drawn"}.get(mode, "White won"))
            if mode == "elsewhere":
                row["at"] = (900, 600, 990, 622)
            score = game.terminal(w, True)
            self.assertEqual(score, {"same": "White won", "old": "Game over: Checkmate"}.get(mode, ""), mode)
            if mode == "old":
                self.assertEqual(game.result(dict(proof=[dict(shows=score)]), w), "Checkmate")

    def test_recap_plays_past_a_move_and_stops_at_the_result(self):
        for goal in ("Play chess and win or draw. Explain your best move.",
                     "Play chess and stop when it ends. Explain your best move.",
                     "Play chess and win or draw. Start with Nf3. Describe the final move."):
            w, offered = Stage(True), []
            def click(row):
                w.did.append(row["label"])
                w.mark("Stalemate" if len(w.did) == len(PLAY) else f"Move {len(w.did)}")
            w.click = click
            def plan(text):
                if len(w.did) == 6 and not offered:
                    offered.append(True)
                    return [dict(do="done", say="My best move was e4.", expect=[dict(shows="Move 6")])]
                return play(w)
            p, d = planner(w, plan)
            p.brain.max_calls = len(PLAY) + 1
            r = p.run(goal, w, pilot.LOCAL_TURNS, d)
            self.assertEqual((r["status"], r["calls"], len(w.did)), ("done", len(PLAY) + 1, len(PLAY)), goal)
            self.assertIn(goal, p.brain.prompts[0])
            self.assertEqual(r["proof"], [dict(shows="Stalemate")])
            self.assertIn("no legal move", r["say"])
            self.assertIn("couldn't verify", r["say"])
            self.assertNotIn("e4", r["say"])
        specific = "Play chess and win or draw by repetition. Start with Nf3. Describe the final move."
        self.assertEqual(horizon.ending("Stalemate", specific, [])[0], "fail")
        self.assertEqual(horizon.ending("Draw by repetition", specific, [])[0], "done")
        self.assertEqual(horizon.ending("You lost", goal, [])[0], "fail")

    def test_a_history_panel_cannot_take_the_next_queued_click_or_supply_a_result(self):
        for mode in ("return", "finish", "stuck", "stop", "new tab", "plain", "restart", "same ply", "split move"):
            with self.subTest(mode=mode):
                w, reads = Stage(True), []
                def show(status, moves, other=True):
                    w.mark(status)
                    last = len(w.rows)
                    w.rows[last].update(at=(120, 80, 260, 102))
                    w.rows[last - 1].update(role="Text", label=moves, at=(120, 115, 260, 137))
                    for i, text in enumerate(("Previous game", "23. Rxd8+ Kxd8", "1-0"), 2):
                        w.rows[last - i].update(role="Text", label=text if other else "",
                                                at=(950, 30 * i, 1090, 30 * i + 22))
                show("Your turn", "3. Bb5", mode not in ("restart", "same ply"))
                def click(row):
                    w.did.append(row["id"])
                    if len(w.did) == 2:
                        show("0-1", "4. Ba4 Nf6")
                        return
                    def read():
                        reads.append(True)
                        if mode == "stop" and len(reads) == 2:
                            p.halted = True
                        if mode == "new tab" and len(reads) == 2:
                            w.url += "/other"
                        if len(reads) > 2 and mode in ("return", "finish"):
                            show("Your turn" if mode == "return" else "0-1", "3. Bb5 a6")
                        else:
                            instead = {"restart": "1. e4", "same ply": "3. Nc3", "split move": "23...Kxd8"}
                            show("1-0", instead.get(mode, "23. Rxd8+ Kxd8"), False)
                        return w
                    w.read = read
                w.click = click
                def plan(text):
                    if not w.did:
                        return [dict(do="click", id=1), dict(do="click", id=2)]
                    self.assertEqual(w.words, "Your turn")
                    w.read = lambda: w
                    return [dict(do="click", id=3), dict(do="look")]
                p, d = planner(w, plan)
                p.brain.max_calls = 2
                goal = GAME if mode == "plain" else GAME + " Tell me who won."
                answer = p.run(goal, w, pilot.LOCAL_TURNS, d)
                self.assertEqual(w.did, [1, 3] if mode == "return" else [1])
                if mode in ("finish", "return"):
                    # GAME asks White to win. The recovered board shows a loss.
                    self.assertEqual(answer["status"], "fail", answer)
                    self.assertEqual(answer["proof"], [dict(shows="0-1")])
                    self.assertIn("Black won", answer["say"])
                else:
                    self.assertEqual(answer["status"], "stopped" if mode in ("stop", "new tab") else "unverified", answer)
                    self.assertFalse(answer.get("on_return") or answer.get("proof"))
                    self.assertLessEqual(len(reads), 16)

    def test_recap_only_quotes_a_fresh_consistent_mating_move(self):
        for mode in ("mate", "stale", "private", "distant", "conflict", "partial", "changed", "opposite",
                     "unbound", "sidebar", "reversed", "stop", "redirect"):
            w = Stage(True)
            if mode != "unbound":
                w.mark("Your turn")
            history = w.rows[len(w.rows) - 1]
            if mode != "unbound":
                history.update(role="Text", label="2. g4 Qh4#" if mode == "stale" else "2. g4")
            result = "White won" if mode == "opposite" else "Black won by checkmate"
            def click(row):
                w.did.append(row["label"])
                w.mark(result)
                history.update(label="2. g4 Qh4#", is_password=mode == "private")
                w.partial = mode == "partial"
                if mode == "distant":
                    history["at"] = (900, 600, 990, 622)
                if mode == "sidebar":
                    w.rows[len(w.rows)]["at"] = (900, 600, 990, 622)
                if mode == "conflict":
                    w.rows[len(w.rows) - 2].update(role="Text", label="2... Qg5#")
                reads = []
                def read():
                    reads.append(True)
                    if len(reads) == 2:
                        if mode == "changed":
                            history["label"] = "2... Qg5#"
                        if mode == "reversed":
                            w.mark("White won")
                        if mode == "stop":
                            p.halted = True
                        if mode == "redirect":
                            w.url += "/other"
                    return w
                w.read = read
            w.click = click
            p, d = planner(w, lambda text: [dict(do="click", id=1), dict(do="click", id=2),
                                             dict(do="done", say="My best move was e4.", expect=[dict(shows=result)])])
            p.brain.max_calls = 1
            r = p.run("Play chess and stop when it ends. Explain your best move.", w, pilot.LOCAL_TURNS, d)
            self.assertEqual((len(w.did), r["calls"]), (1, 1), mode)
            self.assertNotIn("e4", r["say"])
            self.assertNotIn("Qg5", r["say"])
            if mode in ("stop", "redirect"):
                self.assertEqual((r["status"], r["say"]), ("stopped", ""), mode)
                self.assertNotIn("proof", r)
            elif mode in ("unbound", "sidebar", "reversed"):
                self.assertEqual(r["status"], "unverified", mode)
                self.assertNotIn("proof", r)
                self.assertNotIn("Qh4", r["say"])
            elif mode == "mate":
                self.assertEqual(r["status"], "done")
                self.assertIn("2...Qh4#", r["say"])
                self.assertIn("no legal escape", r["say"])
                self.assertIn("can't rank", r["say"])
            else:
                self.assertEqual(r["status"], "done", mode)
                self.assertNotIn("Qh4", r["say"], mode)
                self.assertIn("couldn't verify", r["say"])

    def test_tactical_advice_is_not_a_time_limit(self):
        for whole in ("Play chess until the match is complete", "Play chess until the game has finished",
                      "Play chess and use the Queen’s Gambit only if Black responds with d5",
                      "Play chess and move the white knight only if it is safe",
                      "Play chess and try the King's Indian only if White opens with d4",
                      "Play a full game of chess and leave the rest to me after checkmate",
                      "Play a full game of chess, then I’ll play the next one",
                      "Play chess and pass control to me after stalemate",
                      "Play chess and give control back to me after checkmate",
                      "Play chess and stop after checkmate. Open with e4.",
                      "Play chess and move your knight only if it is safe",
                      "Play a full game of chess and castle only if it is safe",
                      "Play a full game of chess and keep your king safe until you can castle",
                      "Play a full game of chess and use the Sicilian unless White opens with d4",
                      "Play a full game of chess, watch out for mate in two, and play it safe"):
            self.assertTrue(horizon.chess(whole, None, []), whole)
        for limit in ("Play chess until you can castle", "Play chess only if White opens with d4",
                      "Play the chess opening only", "Play chess, then I’ll play the next one",
                      "Play chess and move your pieces toward the center until Black castles, then leave the rest to me.",
                      "Play chess and castle only if it is safe, then leave the game to me",
                      "Play chess and play the opening aggressively, then I’ll take it from here",
                      "Play chess, but hand it over to me after the first turn",
                      "Play chess and pass control to me after Black castles",
                      "Play chess, but move your pieces only if your opponent blunders",
                      "Play chess and move a piece only if White plays d4",
                      "Play chess and stop after checkmate. Before then if you’re losing.",
                      "Play chess for one move. Open with e4.",
                      "Play chess and give control back to me after checkmate, but sooner if I’m losing",
                      "Play chess and hand control back after checkmate, but sooner if I’m losing",
                      "Play chess and give control back after checkmate, or at my signal",
                      "Play chess and give control back to me if I’m losing",
                      "Play chess but move only if White is losing",
                      "Play chess, use the mouse only if it is safe",
                      "Play chess, take your turn only if it is safe",
                      "Play chess, but take control only if White is losing",
                      "Play chess, but don't move unless your opponent blunders",
                      "Play chess and keep your king safe until you can castle, then stop",
                      "Play chess and castle only if it is safe, but play only while winning",
                      "Play chess and use the Sicilian unless White opens with d4, but stop after move ten",
                      "Play chess and look for a mate in two, then play it immediately"):
            self.assertFalse(horizon.chess(limit, None, []), limit)

    def test_loss_is_not_a_win(self):
        w = Stage(True)
        def click(row):
            w.did.append(row["label"])
            w.mark("You lost")
        w.click = click
        p, d = planner(w, lambda t: [dict(do="done", say="I won!", expect=[dict(shows="You lost")])] if w.did else play(w))
        r = p.run(GAME, w, pilot.LOCAL_TURNS, d)
        self.assertEqual((r["status"], len(w.did)), ("fail", 1))
        self.assertIn("lost", r["say"])
        self.assertNotIn("won", r["say"])

    def test_board_result_in_context(self):
        w = Stage(True)
        p, d = planner(w, lambda t: [dict(do="done", expect=[dict(shows="Checkmate")])] if len(w.did) == 1 and
                       "Problem:" not in t else play(w))
        click = w.click
        def change(row):
            click(row)
            if len(w.did) == 1:
                w.mark("Checkmate in 3")
        w.click = change
        r = p.run(GAME, w, pilot.LOCAL_TURNS, d)
        self.assertEqual((r["status"], len(w.did)), ("done", len(PLAY)))
        self.assertEqual(horizon.ending("Black won", GAME, [])[0], "fail")
        self.assertEqual(horizon.ending("0-1", "Win this game", ["user: I am playing black"])[0], "done")
        self.assertEqual(horizon.ending("1-0", "Win this game", ["assistant: You play white"])[0], "unverified")
        self.assertEqual(horizon.ending("Checkmate", GAME, [])[0], "unverified")
        self.assertEqual(horizon.ending("White won", "Win this game", [])[0], "unverified")
        def board(words):
            return horizon.result(dict(expect=[dict(shows=words)]))
        self.assertFalse(board("White wins in 3"))
        self.assertFalse(board("Offer a draw"))
        self.assertEqual(board("Game over. Black won"), "Black won")
        draw = board("It is a draw by stalemate")
        self.assertEqual(horizon.ending(draw, GAME, []), ("fail", "The game ended in a draw by stalemate."))
        self.assertEqual(horizon.ending(draw, "Play this game", [])[0], "done")
        self.assertIn("repetition", horizon.ending(board("Draw by repetition"), GAME, [])[1])

    def test_pattern_after_changing_ids(self):
        presses = ["pressed Bishop on d6", "pressed To e7", "pressed Bishop on e7", "pressed To d6"]
        self.assertFalse(horizon.pattern(presses, True))
        self.assertIn("d6 e7 e7 d6", horizon.pattern(presses * 2, True))
        self.assertFalse(horizon.pattern(["Next"] * 100, False))
        self.assertIn("change approach", horizon.pattern(["First", "Back"] * 3, False))

    def test_advice_cannot_end_a_game(self):
        w = Stage(True)
        offered = []
        def plan(text):
            if len(w.did) == 10 and not offered:
                offered.append(text)
                return [dict(do="think", needs="picture")]
            return play(w)
        p, d = planner(w, plan)
        result = p.run(GAME, w, pilot.LOCAL_TURNS, d)
        self.assertEqual((len(offered), result["status"], w.did), (1, "done", ["Square " + x for x in PLAY]))
        self.assertIn("think only answers a question", p.brain.prompts[11])

        for goal, status in ((GAME, "unverified"), ("How should I play chess?", "think")):
            w = Stage(True)
            p, d = planner(w, lambda text: [dict(do="think", needs="window")])
            result = p.run(goal, w, pilot.LOCAL_TURNS, d)
            self.assertEqual((result["status"], w.did), (status, []))
            self.assertLessEqual(result["calls"], horizon.PATIENCE)

    def test_repeated_chess_line(self):
        for forced in (False, True):
            w = Stage(True)
            route = "f3 e5 e5 f3 f3 e5 e5 f3".split()
            offered, made = [], []
            def plan(text):
                if len(w.did) == len(PLAY):
                    return [dict(do="done", expect=[dict(shows="White won by checkmate")])]
                if len(w.did) == len(route):
                    offered.append(text)
                    square = "f3" if forced or len(offered) == 1 else "e2"
                else:
                    square = route[len(w.did)] if len(w.did) < len(route) else PLAY[len(w.did)]
                return [dict(do="click", id=w.buttons.index(square) + 1), dict(do="look")]
            p, d = planner(w, plan)
            def renew():
                p.brain.close()
                p.brain = Script(plan)
                made.append(p.brain)
                return True
            p.renew = renew
            result = p.run(GAME, w, pilot.LOCAL_TURNS, d)
            self.assertEqual((result["status"], len(offered), len(made)), ("done", 2, 1))
            self.assertIn("held back that press on f3", offered[1])
            self.assertIn(GAME, offered[1])
            self.assertEqual(w.did[8], "Square f3" if forced else "Square e2")
            self.assertEqual(len(w.did), len(PLAY))

    def test_approval_and_stale_approval(self):
        for stale in (False, True):
            w = Stage()
            p, d = planner(w, lambda t: "click 1\nlook\n")
            asked = []
            p.risk = lambda *a: "Send this message"
            p.approve = lambda *a, **k: asked.append(1) or stale
            p.gone = lambda: stale and bool(asked)
            r = p.run(WORK, w, pilot.LOCAL_TURNS, d)
            self.assertEqual((r["status"], len(asked), w.did), ("stopped" if stale else "declined", 1, []))

    def test_stop_while_showing_an_approved_target_prevents_dispatch(self):
        w, approved, shown = Stage(), [], []
        p, d = planner(w, lambda t: "click 1\nlook\n")
        p.risk = lambda *a: "Send this message"
        p.approve = lambda *a, **kw: approved.append(True) or True
        def outline(row, **kw):
            if kw.get("hold"): return  # amber while asking, before the actual target highlight
            shown.append(row["label"])
            p.halted = True
        p.touch = outline
        result = p.run(WORK, w, pilot.LOCAL_TURNS, d)
        self.assertEqual((approved, shown, result["status"], w.did), ([True], ["Adjust"], "stopped", []))

    def test_refresh_cannot_redirect_a_move_or_a_returning_watch(self):
        for goal, when in ((GAME, "read"), (GAME, "outline"), (MONITOR, "wake")):
            with self.subTest(when=when):
                w = Stage(game=True)
                w.mark("Your turn")
                returning = Fake(where=horizon.target(w), recap="") if goal == MONITOR else None
                switched = []
                def switch():
                    switched.append(True)
                    w.url = "https://practice.invalid/different-match"
                    return w
                def plan(text):
                    if when == "read": w.recent = switch
                    return "click 1\nlook\n"
                p, d = planner(w, plan)
                if when == "wake": w.recent = switch
                if when == "outline":
                    def outline(row, *, hwnd):
                        self.assertEqual(hwnd, w.at["window_id"])
                        switch()
                    p.touch = outline
                result = p.run(goal, w, pilot.LOCAL_TURNS, d, returning=returning)
                self.assertTrue(switched)
                self.assertEqual((result["status"], w.did), ("stopped", []))
                if returning: self.assertFalse(p.brain.prompts)

    def test_live_document_and_address_both_have_to_match_before_input(self):
        for signal in ("new route", "another tab", "missing", "error", "stop"):
            with self.subTest(signal=signal):
                w = Stage(game=True)
                w.mark("Your turn")
                w.url = "https://practice.invalid/first"
                w.doc = object()
                p, d = planner(w, lambda text: "click 1\nlook\n")
                probes = []
                def shown(_):
                    probes.append(signal)
                    if signal == "stop": p.halted = True
                    if signal == "error": raise OSError("window closed")
                    return "practice.invalid/second" if signal == "new route" else "practice.invalid/first"
                bar = Fake(GetCurrentPropertyValue=shown)
                api = Fake(ElementFromHandle=lambda h: h, CompareElements=lambda a, b: a is b)
                doc = object() if signal == "another tab" else w.doc
                page = Fake(client=lambda: api, showing=lambda a, b: doc, address_of=lambda d: w.url,
                            VALUE=1, field=lambda h: None if signal == "missing" else bar)
                with patch.dict(sys.modules, page=page):
                    r = p.run(GAME, w, pilot.LOCAL_TURNS, d)
                self.assertEqual((r["status"], w.did), ("stopped", []))
                if signal in ("stop", "new route", "error"): self.assertTrue(probes)
        root = "https://www.practice.invalid/"
        for form in ("practice.invalid", "www.practice.invalid/", root):
            self.assertTrue(horizon.shown_address(root, form))
        for form in ("practice.invalid/game", "practice.invalid.example", "http://www.practice.invalid/", ""):
            self.assertFalse(horizon.shown_address(root, form))

    def test_repeating_stream_after_a_click(self):
        w = Stage()
        p, d = planner(w, None)
        def stuck(text, on_text=None, picture=None):
            on_text("click 1\n")
            raise app.brains.Repeated("a loop")
        p.brain.ask = stuck
        fresh = Script(lambda t: [dict(do="done", expect=[dict(shows="Rendered layer 1")])])
        def renew():
            p.brain = fresh
            return True
        p.renew = renew
        result = p.run(WORK, w, pilot.LOCAL_TURNS, d)
        self.assertEqual((result["status"], w.did), ("done", ["Adjust"]))
        self.assertEqual(len(fresh.prompts), 1)
        self.assertIn("Rendered layer 1", fresh.prompts[0])
        self.assertIn("response looped", fresh.prompts[0])
        self.assertIn("Steps that already ran", fresh.prompts[0])

    def test_a_loop_cannot_become_unlimited_retries(self):
        for error, limit, expected in ((app.brains.Repeated("a loop"), pilot.LOCAL_TURNS, 2),
                                       (app.brains.Repeated("a loop"), 8, 0),
                                       (app.brains.Refused("no"), pilot.LOCAL_TURNS, 0),
                                       (app.brains.Down("a missing key"), pilot.LOCAL_TURNS, 0)):
            made, w = [], Stage()
            def stuck(text):
                raise error
            p, d = planner(w, stuck)
            def renew():
                p.brain = Script(stuck)
                made.append(p.brain)
                return True
            p.renew = renew
            result = p.run(WORK, w, limit, d)
            self.assertEqual((result["status"], len(made), w.did), ("error", expected, []))

    def test_delayed_action_and_transient_planner_fault(self):
        w = Stage()
        p, d = planner(w, lambda t: "click 1\nlook\n")
        original = p.brain
        def fail_after_action(text):
            if w.did:
                raise RuntimeError("context gone")
            return "click 1\nlook\n"
        original.plan = fail_after_action
        fresh = Script(lambda t: [dict(do="done", expect=[dict(shows="Rendered layer 1")])])
        p.mend = lambda e: fresh
        r = p.run(WORK, w, pilot.LOCAL_TURNS, d)
        self.assertEqual((r["status"], w.did), ("done", ["Adjust"]))
        self.assertIn(WORK, fresh.prompts[0])
        self.assertIn("Steps that already ran", fresh.prompts[0])

    def test_only_owner(self):
        self.assertEqual(horizon.watching(SESSIONS), "sessions")
        self.assertEqual(horizon.watching("Handle all my sessions and run everything while I'm gone"), "sessions")
        self.assertEqual(horizon.watching(MONITOR), "window")
        self.assertEqual(horizon.watching('Keep working on this until I say "stop"'), "window")
        for other in ('Type "Watch this until I say stop"', "Tell Ana to handle all sessions while I'm away",
                      "Don't monitor my sessions while I'm gone", "Check on my sessions once", "Explain how to run forever",
                      "Watch this until it stops", "Handle my sessions for ten minutes", "How to run forever"):
            self.assertFalse(horizon.watching(other), other)
        self.assertTrue(horizon.chess("Now win the game", None, ["user: " + GAME]))
        self.assertFalse(horizon.chess("Play one move of chess", None, []))
        self.assertFalse(horizon.result(dict(expect=[dict(gone="You won")])))
        for text in ("Checkmate in 3", "White wins if Black blunders", "No checkmate yet", "Previous game 1-0", "Can you win?"):
            self.assertFalse(horizon.result(dict(expect=[dict(shows=text)])), text)
        self.assertTrue(horizon.result(dict(expect=[dict(shows="White won by checkmate")])))
        self.assertTrue(horizon.remit("sessions", "Watch my sessions while I'm gone", dict(do="agent", act="check")))
        self.assertEqual(steps.short("look wait"), dict(do="look", wait=True))
        self.assertEqual(steps.brief(dict(do="look", wait=True)), "look wait")


class ChessSidebar(unittest.TestCase):
    def test_only_a_fresh_confirmed_selection_can_finish_a_pair_on_your_turn(self):
        for change in ("none", "wrong", "already selected", "new move", "partial", "late result",
                       "renumbered", "disabled", "stopped", "address", "last refresh"):
            with self.subTest(change=change):
                cells = [dict(role="Button", label=f"Square {file}{8-rank}",
                              at=(12+64*i, 40+64*rank, 76+64*i, 104+64*rank))
                         for rank in range(8) for i, file in enumerate("abcdefgh")]
                w = rig.Page(dict(role="Text", label="Your turn", at=(8, 8, 208, 30)), *cells,
                             dict(role="Button", label="e5", at=(586, 36, 664, 62)),
                             title="Practice Chess", url="https://practice.invalid/board/5")
                ids = {r.get("label"): i for i, r in w.rows.items()}
                source, dest = ids["Square e2"], ids["Square e4"]
                if change == "already selected":
                    w.rows[1]["label"] += "\nSelected d2"
                def click(row):
                    w.did.append(row["label"])
                    if len(w.did) == 2:
                        w.rows[1]["label"] = "White won"
                        return
                    w.rows[1]["label"] = "Your turn\nSelected " + ("d2" if change == "wrong" else "e2")
                    if change == "new move":
                        w.rows[ids["e5"]]["label"] = "c5"
                    if change == "disabled":
                        w.rows[dest]["enabled"] = False
                    reads = []
                    def read():
                        reads.append(True)
                        if len(reads) == 2:
                            if change == "renumbered":
                                w.rows[dest]["label"] = "Square e5"
                            elif change == "late result":
                                w.rows[1]["label"] = "Black won"
                            elif change == "partial":
                                w.partial = True
                            elif change == "stopped":
                                p.halted = True
                        return w
                    w.read = read
                def same_page(window, bound):
                    if w.did and change == "last refresh":
                        w.rows[1]["label"] = "Your turn\nSelected f2"
                    return not (w.did and change == "address")
                w.click = click
                p, d = planner(w, lambda _: [dict(do="fail", say="Board changed")] if w.did else [
                    dict(do="click", id=source), dict(do="click", id=dest), dict(do="look")])
                with patch.object(horizon, "same_page", side_effect=same_page):
                    result = p.run(GAME, w, pilot.LOCAL_TURNS, d)
                self.assertEqual(w.did, ["Square e2", "Square e4"] if change == "none" else ["Square e2"])
                if change == "none":
                    self.assertEqual((result["calls"], result["status"]), (1, "done"))
                elif change in ("stopped", "address", "last refresh"):
                    self.assertEqual(result["status"], "stopped")

    def rapid_board(self, sidebar="", *, drag=False, black=False):
        # The local practice board replies immediately. Neither the square
        # names nor "Your turn" changes when a pair of moves is complete.
        moves = ("e4 e5 Nf3 d6 d4 Bg4 dxe5 Bxf3 Qxf3 dxe5 Bc4 Nf6 Qb3 Qe7 Nc3 c6 "
                 "Bg5 b5 Nxb5 cxb5 Bxb5+ Nbd7 O-O-O Rd8 Rxd7 Rxd7 Rd1 Qe6 Bxd7+ Nxd7 Qb8+ Nxb8 Rd8#").split()
        ours = ("e2 e4 g1 f3 d2 d4 d4 e5 d1 f3 f1 c4 f3 b3 b1 c3 c1 g5 c3 b5 "
                 "c4 b5 e1 c1 d1 d7 h1 d1 b5 d7 b3 b8 d1 d8").split()
        if black:
            moves = "Nf3 f5 Nd4 Na6 h4 Rb8 Rh2 Kf7 Nc6 Ke8 Nc3 Nf6 Nd5 Nc5 Ne3 b6 Rh1 Na6 c3 Rg8 Qc2 Nd5 Rh2 Nf6 Qa4 Nb4 Qb3 e6 Nd1 e5 Qc2 Nxc2#".split()
            ours = "f7 f5 b8 a6 a8 b8 e8 f7 f7 e8 g8 f6 a6 c5 b7 b6 c5 a6 h8 g8 f6 d5 d5 f6 a6 b4 e7 e6 e6 e5 b4 c2".split()
        winner = "Black" if black else "White"
        w = rig.Page(title="Offline chess", url="https://practice.invalid/board")
        squares = [dict(role="Button", label=f"Square {file}{rank+1 if black else 8-rank}",
                        at=(12+64*i, 40+64*rank, 76+64*i, 104+64*rank))
                   for rank in range(8) for i, file in enumerate("hgfedcba" if black else "abcdefgh")]
        def render():
            n = len(w.did) // 2
            mate = not sidebar and len(w.did) == len(ours)
            rows = [dict(role="Text", label=winner + " won by checkmate" if mate else "Your turn",
                         at=(0, 8, 216 if mate else 92, 32))]
            if sidebar and sidebar not in ("wrong move", "replaced"):
                rows.append(dict(role="Text", label=sidebar, at=(544, 36, 740, 62)))
            if sidebar == "Scoreboard":
                rows.append(dict(role="Text", label=f"White wins: {12 + n}", at=(544, 62, 740, 88)))
                rows.append(dict(role="Text", label="Black wins: 9", at=(544, 88, 740, 114)))
            else:
                # When playing Black the list already contains White's first move.
                plies = 2 * n + int(black and not mate)
                for j in range((plies + 1) // 2):
                    y = 36 + 26 * (j + bool(sidebar))
                    rows.append(dict(role="Text", label=f"{j + 1}.", at=(544, y, 584, y + 26)))
                    for k, move in enumerate(moves[2*j:min(2*j+2, plies)]):
                        if sidebar == "wrong move" or sidebar == "replaced" and n >= 2 and j == k == 0:
                            move = "a6"
                        x = 584 + 78*k
                        rows.append(dict(role="Button", label=move, at=(x, y, x + 78, y + 26)))
            w.rows = rig.Page(*rows, *squares).rows
        def click(row):
            w.did.append(row["label"])
            render()
        early = []
        def plan(text):
            if len(w.did) == 6 and not early:
                early.append(True)
                return [dict(do="done", say="Done.", expect=[dict(shows="Your turn")])]
            if len(w.did) == len(ours):
                return [dict(do="done", say=winner + " won.", expect=[dict(shows=winner + " won by checkmate")])]
            def target(square):
                return next(i for i, row in w.rows.items() if row["label"] == "Square " + square)
            n = len(w.did)
            if drag:
                return [{"do": "drag", "from": target(ours[n]), "to": target(ours[n + 1])}, dict(do="look")]
            return [dict(do="click", id=target(ours[n])), dict(do="look")]
        render()
        w.click = click
        p, d = planner(w, plan)
        if drag:
            def serve(step, window):
                # Simulate one completed drag. The board redraws only after
                # both points have passed the planner's dispatch check.
                pair = [window.rows[step[key]] for key in ("from", "to")]
                step.before_drag(*(window.point(row) for row in pair))
                window.did.extend(row["label"] for row in pair)
                render()
            part = Fake(DO={"drag"}, serve=serve)
            p.host = Fake(addons={"strokes": part}, owner=lambda do: part if do == "drag" else None)
        with patch.object(pilot.native.u, "IsWindow", return_value=True):
            result = p.run("Play a full game of chess for me and don't stop after three moves", w, pilot.LOCAL_TURNS, d)
        return result, w.did, ["Square " + x for x in ours], early

    def test_adjacent_split_moves_keep_the_live_board_playing_after_move_three(self):
        result, clicks, expected, early = self.rapid_board()
        self.assertEqual(early, [True])
        self.assertEqual(clicks, expected)
        self.assertEqual(result["status"], "done")
        self.assertEqual(result["proof"], [dict(shows="White won by checkmate")])

    def test_adjacent_split_moves_renew_play_after_verified_drags(self):
        result, endpoints, expected, early = self.rapid_board(drag=True)
        self.assertEqual(early, [True])
        self.assertEqual(endpoints, expected)
        self.assertGreater(result["calls"], horizon.PATIENCE)
        self.assertEqual(result["status"], "done")
        self.assertEqual(result["proof"], [dict(shows="White won by checkmate")])

    def test_black_drags_start_after_white_and_follow_the_rotated_board(self):
        result, endpoints, expected, early = self.rapid_board(drag=True, black=True)
        self.assertEqual(early, [True])
        self.assertEqual(endpoints, expected)
        self.assertGreater(result["calls"], horizon.PATIENCE)
        self.assertEqual(result["status"], "done")
        self.assertEqual(result["proof"], [dict(shows="Black won by checkmate")])

    def test_adjacent_moves_to_another_square_cannot_renew_drags(self):
        result, endpoints, expected, early = self.rapid_board("wrong move", drag=True)
        self.assertEqual(early, [True])
        self.assertEqual(endpoints, expected[:len(endpoints)])
        self.assertLessEqual(result["calls"], horizon.PATIENCE)
        self.assertNotEqual(result["status"], "done")
        self.assertNotIn("proof", result)

    def test_changing_an_accepted_move_stops_before_the_next_click(self):
        result, clicks, expected, _ = self.rapid_board("replaced")
        self.assertEqual(clicks, expected[:4])
        self.assertNotEqual(result["status"], "done")

    def test_an_unrelated_sidebar_does_not_extend_play_on_a_frozen_board(self):
        for sidebar in ("Previous game", "Other game", "Scoreboard", "wrong move"):
            with self.subTest(sidebar=sidebar):
                result, clicks, expected, early = self.rapid_board(sidebar)
                self.assertEqual(early, [True])
                self.assertEqual(clicks, expected[:len(clicks)])
                self.assertLessEqual(result["calls"], horizon.PATIENCE)
                self.assertNotEqual(result["status"], "done")

    def board(self, status, moves, previous=None, *, previous_x=950):
        def line(text, x, y):
            return dict(role="Text", label=text, at=(x, y, x + 140, y + 22))

        rows = [line(status, 120, 80), line(moves, 120, 115)]
        if previous is not None:
            rows += [line("Previous game", previous_x, 80), line("23. Rxd8+ Kxd8", previous_x, 110)]
            if previous:
                rows.append(line(previous, previous_x, 140))
        return rig.Page(*rows, title="Chess", url="https://practice.invalid/board/12")

    def test_early_done_and_previous_score_do_not_spend_the_opponents_turn(self):
        w = self.board("Your turn", "2. Nf3 Nc6", "1-0")
        squares = ["f1", "b5", "e1", "g1"]
        for i, square in enumerate(squares, 6):
            w.rows[i] = dict(w.rows[1], id=i, role="Button", label="Square " + square, at=(40*i, 240, 40*i+35, 275))
        clock, early, waits = Fake(now=0), [], []
        clock.monotonic = lambda: clock.now
        def sleep(seconds):
            clock.now += seconds
            if clock.now > 60:
                p.halted = True
        clock.sleep = sleep
        def click(row):
            w.did.append(row["label"])
            if len(w.did) == 2:
                w.rows[1]["label"], w.rows[2]["label"] = "Opponent is thinking", "3. Bb5"
            elif len(w.did) == 4:
                w.rows[1]["label"], w.rows[2]["label"] = "White won", "4. O-O"
        def read():
            if len(w.did) == 2 and clock.now >= 45:
                w.rows[1]["label"], w.rows[2]["label"] = "Your turn", "3. Bb5 a6"
            return w
        def plan(text):
            if len(w.did) == 2:
                if not early:
                    early.append(text)
                    return [dict(do="done", expect=[dict(shows="1-0")])]
                if w.rows[1]["label"] != "Your turn":
                    waits.append(text)
                    return [dict(do="look", wait=True)]
            return [dict(do="click", id=6 + len(w.did)), dict(do="look")]
        w.click, w.read = click, read
        p, d = planner(w, plan)
        with patch.object(horizon, "time", clock):
            result = p.run(GAME + " Tell me who won.", w, pilot.LOCAL_TURNS, d)
        self.assertEqual((len(early), len(waits)), (1, 1))
        self.assertTrue(45 <= clock.now < 48)
        self.assertEqual(w.did, ["Square " + x for x in squares])
        self.assertEqual((result["status"], result["proof"]), ("done", [dict(shows="White won")]))

    def test_wait_on_the_opposite_color_and_resume_on_our_color(self):
        for side, other, squares, start, played, reply, last in (
                ("White", "Black", "f1 b5 b5 a4", "2. Nf3 Nc6", "3. Bb5", "3. Bb5 a6", "4. Ba4"),
                ("Black", "White", "a7 a6 g8 f6", "3. Bb5", "3. Bb5 a6", "4. Ba4", "4. Ba4 Nf6")):
            for lingering in (False, True):
                with self.subTest(side=side, lingering=lingering):
                    w = self.board(side + " to move", start, "1-0")
                    for i, square in enumerate(squares.split(), 6):
                        w.rows[i] = dict(w.rows[1], id=i, role="Button", label="Square " + square,
                                         at=(40*i, 240, 40*i+35, 275))
                    tick, waits = Fake(now=0), []
                    def click(row):
                        w.did.append(row["label"])
                        if len(w.did) == 2:
                            w.rows[1]["label"] = "Opponent is thinking" if lingering else other + " to move"
                            w.rows[2]["label"] = played
                        if len(w.did) == 4:
                            w.rows[1]["label"], w.rows[2]["label"] = side + " won", last
                    def read():
                        if len(w.did) == 2 and tick.now >= 65:
                            w.rows[1]["label"] = "Opponent is thinking" if lingering else ""
                            w.rows[2]["label"] = reply + "\n" + side + " to move"
                        return w
                    def plan(text):
                        if len(w.did) == 2 and tick.now < 65:
                            waits.append(tick.now)
                            return [dict(do="look", wait=True)]
                        return [dict(do="click", id=6 + len(w.did)), dict(do="look")]
                    w.click, w.read = click, read
                    p, d = planner(w, plan)
                    def sleep(seconds):
                        tick.now += seconds
                        if tick.now > 75:
                            p.halted = True
                    with patch.object(horizon, "time", Fake(monotonic=lambda: tick.now, sleep=sleep)):
                        result = p.run(GAME.replace("White", side), w, pilot.LOCAL_TURNS, d)
                    self.assertEqual(len(waits), 1)
                    self.assertTrue(65 <= tick.now < 68)
                    self.assertEqual(w.did, ["Square " + x for x in squares.split()])
                    self.assertEqual((result["status"], result["proof"]), ("done", [dict(shows=side + " won")]))

    def test_color_wait_needs_an_assigned_side_and_a_live_status(self):
        w = self.board("Black to move", "3. Bb5")
        self.assertIsNone(horizon.waiting(w, horizon.Match(w)))
        self.assertFalse(horizon.board_ready(w, horizon.Match(w)))
        game = horizon.match(GAME, w, [])
        w.rows[3] = dict(w.rows[1], id=3, label="White to move", at=(950, 80, 1090, 102))
        self.assertEqual(horizon.waiting(w, game), "the other player")
        self.assertFalse(horizon.board_ready(w, game))
        tick = Fake(now=0)
        with patch.object(horizon, "time", Fake(monotonic=lambda: tick.now, sleep=lambda n: setattr(tick, "now", tick.now+n))):
            self.assertIsNone(horizon.Progress(w).still(w, lambda: tick.now >= 2, lambda: w, True, game))
        self.assertLess(tick.now, 2.1)
        w.rows[2]["label"] = "3. Bb5\nWhite to move"
        self.assertIsNone(horizon.waiting(w, game))
        self.assertFalse(game.advance(w, True, True))  # contradictory turns are not progress
        self.assertFalse(game.verified)
        w.rows[2]["label"] = "3. Bb5\nWhite won"
        self.assertTrue(horizon.board_ready(w, game))
        self.assertEqual(game.terminal(w, True, reread=w.read), "")
        w.rows[2]["label"] = "3. Bb5"
        w.url += "/other"
        self.assertIsNone(horizon.waiting(w, game))

    def test_previous_score_does_not_wake_a_wait_but_a_live_change_does(self):
        for after, fresh in ((0, "Your turn"), (45, "Your turn"), (45, "White won"), (45, "White won\nBlack won"),
                             (0, "Stop"), (1, "Stop")):
            with self.subTest(after=after, fresh=fresh):
                w = self.board("Your turn", "2. Nf3 Nc6", "1-0")
                game, progress = horizon.match(GAME, w, []), horizon.Progress(w)
                w.rows[1]["label"], w.rows[2]["label"] = "Opponent is thinking", "3. Bb5"
                self.assertTrue(progress.update(w, True, [], 0, game))
                tick = Fake(now=0)
                clock = Fake(monotonic=lambda: tick.now, sleep=lambda n: setattr(tick, "now", tick.now + n))
                def stopped():
                    return tick.now >= (after if fresh == "Stop" else 55)
                def read():
                    if tick.now >= 5:
                        w.rows[5]["label"] = "White won"    # old game, same sidebar
                    if tick.now >= after and fresh != "Stop":
                        # The opponent label can linger while the new turn or result appears.
                        w.rows[2]["label"] = fresh
                    return w.rows[2]["label"]
                if not after and fresh != "Stop":
                    read()
                with patch.object(horizon, "time", clock):
                    got = progress.still(w, stopped, read, True, game)
                self.assertEqual(got, None if fresh == "Stop" else fresh)
                self.assertTrue(after <= tick.now < after + (.1 if fresh == "Stop" else 2.1))
                if fresh == "White won\nBlack won":
                    w.rows[1]["label"] = ""
                    self.assertEqual(game.terminal(w, False), "")
                    self.assertFalse(game.result(dict(expect=[dict(shows="White won")]), w))

    def test_an_equal_live_score_or_uncertain_source_still_wakes_the_board(self):
        w = self.board("Opponent is thinking", "3. Bb5", "1-0")
        game = horizon.Match(w)
        # Browsers expose Text rows again as labels. That mirror is not a
        # second, unplaced result. An actual second line, including OCR, is.
        w.labels = [r["label"] for r in w.body if r["role"] == "Text"]
        self.assertFalse(horizon.board_ready(w, game))
        self.assertEqual(horizon.waiting(w, game), "the other player")
        for source in ("local", "no position", "no history", "ocr", "turn", "other tab", "ambiguous"):
            with self.subTest(source=source):
                w = self.board("Opponent is thinking", "3. Bb5", "1-0")
                if source == "local":
                    w.rows[2]["label"] = "3. Bb5\n1-0"
                elif source == "no position":
                    w.rows[6] = dict(w.rows[5], id=6, at=(0, 0, 0, 0))
                elif source == "no history":
                    w.rows[4]["label"] = "Moves"
                elif source == "other tab":
                    w.url += "/elsewhere"
                elif source == "ambiguous":
                    w.rows[5]["at"] = (400, 142, 550, 164)
                else:
                    w.ocr = "1-0" if source == "ocr" else "It's your move!"
                self.assertTrue(horizon.board_ready(w, game))
        w = self.board("Opponent is thinking", "3. Bb5", "1-0")
        w.labels = ["Connection failed"]
        self.assertIsNone(horizon.waiting(w, game))

    def test_result_wakes_before_the_opponent_label_clears(self):
        self.check_result_wake(GAME + " Tell me who won.")

    def test_plain_game_wakes_before_the_opponent_label_clears(self):
        self.check_result_wake(GAME)

    def check_result_wake(self, goal):
        for score, clears, expected in (("Black won by checkmate", True, "fail"),
                                        ("Draw by agreement", True, "fail"),
                                        ("Black timed out", True, "done"),
                                        ("Black won by checkmate", False, "unverified")):
            with self.subTest(score=score, clears=clears):
                w = self.board("Your turn", "1. f3 e5", "1-0")
                for i, square in enumerate(("g2", "g4", "e1"), 6):
                    w.rows[i] = dict(w.rows[1], id=i, role="Button", label="Square " + square,
                                     at=(40 * i, 240, 40 * i + 35, 275))
                clock, reads = Fake(now=0), []
                clock.monotonic = lambda: clock.now
                def sleep(seconds):
                    clock.now += seconds
                    if clock.now > 80:
                        p.halted = True
                clock.sleep = sleep
                def click(row):
                    w.did.append(row["label"])
                    if len(w.did) == 2:
                        w.rows[1]["label"], w.rows[2]["label"] = "Opponent is thinking", "2. g4"
                def read():
                    if clock.now >= 5:
                        w.rows[5]["label"] = "White won"    # unrelated result in the sidebar
                    if clock.now >= 65:
                        reads.append(clock.now)
                        if len(reads) > 20:
                            p.halted = True
                        if clears and len(reads) > 1:
                            w.rows[1]["label"] = ""
                        moves = "2. g4 Qh4#" if "checkmate" in score else "2. g4"
                        w.rows[2]["label"] = moves + "\n" + score
                    return w
                def plan(text):
                    if len(w.did) == 2 and not reads:
                        return [dict(do="look", wait=True)]
                    if len(w.did) >= 3:
                        return [dict(do="fail", say="Played after the result.")]
                    # A fourth call would play on after the result.
                    return [dict(do="click", id=6 + len(w.did)), dict(do="look")]
                w.click, w.read = click, read
                p, d = planner(w, plan)
                with patch.object(horizon, "time", clock):
                    result = p.run(goal, w, pilot.LOCAL_TURNS, d)
                self.assertEqual((w.did, len(p.brain.prompts)), (["Square g2", "Square g4"], 3))
                self.assertTrue(2 <= len(reads) <= 20)
                self.assertEqual(result["status"], expected)
                self.assertEqual(result.get("proof"), [dict(shows=score)] if clears else None)

    def test_result_overlap_has_one_chance_to_clear_on_the_same_board(self):
        for change in ("switch", "lost", "different board", "partial", "still active", "stop"):
            with self.subTest(change=change):
                w = self.board("Your turn", "1. f3 e5", "1-0")
                game = horizon.match(GAME + " Tell me who won.", w, [])
                w.rows[1]["label"] = "Opponent is thinking"
                w.rows[2]["label"] = "2. g4 Qh4#\nBlack won by checkmate"
                def update():
                    if change == "stop":
                        raise pilot.Halt()
                    if change != "still active":
                        w.rows[1]["label"] = ""
                    if change == "switch":
                        w.rows[2]["label"] = "2. g4\nWhite won"
                    if change == "lost":
                        w.rows[2]["label"] = "2. g4"
                    if change == "different board":
                        w.at["window_id"] = 9001
                    if change == "partial":
                        w.partial = True
                once = Mock(side_effect=update)
                if change == "stop":
                    with self.assertRaises(pilot.Halt):
                        game.terminal(w, True, reread=once)
                else:
                    self.assertEqual(game.terminal(w, True, reread=once), "")
                once.assert_called_once_with()

    def test_clearing_the_turn_does_not_refresh_a_preexisting_result(self):
        w = self.board("Your turn", "1. f3 e5\nWhite won", "0-1")
        game = horizon.match(GAME + " Tell me who won.", w, [])
        w.rows[1]["label"], w.rows[2]["label"] = "Opponent is thinking", "2. g4\nWhite won"
        self.assertIsNone(game.terminal(w, True))
        w.rows[1]["label"] = ""
        self.assertIsNone(game.terminal(w, False))
        self.assertFalse(game.result(dict(expect=[dict(shows="White won")]), w))

    def test_previous_game_cannot_end_move_three(self):
        for before, after in (("1-0", "White won"), ("", "1-0")):
            start = self.board("White to move", "2. Nf3 Nc6", before)
            current = self.board("Black to move", "3. Bb5", after)
            with self.subTest(recap=True, after=after):
                game = horizon.match(GAME + " Tell me who won.", start, [])
                self.assertIsNone(game.terminal(current, True))
                self.assertIsNone(game.terminal(current, False))
            with self.subTest(recap=False, after=after):
                game = horizon.match(GAME, start, [])
                game.advance(current, True, True)
                self.assertFalse(game.result(dict(expect=[dict(shows=after)]), current))

    def test_two_moves_shared_with_collapsed_history_need_a_live_continuation(self):
        start = self.board("Your turn", "1. e4 e5", "0-1")
        start.rows[4]["label"] = "2. Nf3 Nc6"
        record = "1.e4 e5 2.Nf3 Nc6"
        def after(*squares):
            game = horizon.Match(start)
            for square in squares:
                game.square(square)
            return game

        current = self.board("Your turn", record)
        game = after("g1", "f3")
        self.assertFalse(game.displaced(current))
        self.assertTrue(game.advance(current, True, True))
        self.assertTrue(game.verified)
        self.assertEqual(game.ply, 4)
        self.assertFalse(game.displaced(current))
        stale = self.board("0-1", record)
        self.assertFalse(game.terminal(stale, True))
        self.assertFalse(game.result(dict(proof=[dict(shows="0-1")]), stale))
        self.assertFalse(game.evidence(stale))
        for changed in ("2. Nf3 Nc6", "1. d4 e5 2. Nf3 Nc6", "1. e4 e5 2. Nf3 d6"):
            self.assertTrue(game.displaced(self.board("Your turn", changed)))
        self.assertFalse(game.displaced(current))
        self.assertTrue(game.advance(self.board("Opponent's turn", record + " 3.Bb5"), True, True))
        for taps in ((), ("g1",), ("g1", "h3")):
            self.assertTrue(after(*taps).displaced(current))

        for status, moves in (("Your turn", "2. Nf3 Nc6"), ("Your turn", "1.e4 2.Nf3 Nc6"),
                              ("Your turn", "1.e4 c5 2.Nf3 Nc6"), ("Your turn", "1.e4 e5 2.Nf3 Nc6 2...d6"),
                              ("", record), ("Opponent's turn", record), ("0-1", record)):
            with self.subTest(status=status, moves=moves):
                game = after("g1", "f3")
                candidate = self.board(status, moves)
                self.assertTrue(game.displaced(candidate))
                self.assertFalse(game.advance(candidate, True, True))
                self.assertEqual(game.ply, 2)
                self.assertFalse(game.terminal(candidate, True))
        current.rows[1]["at"] = (120, 380, 260, 402)
        self.assertTrue(after("g1", "f3").displaced(current))
        for extra in ("2... d6", "1.e4 c5", "Your turn", "Previous game"):
            other = self.board("Your turn", record)
            other.rows[3] = dict(role="Text", label=extra, at=(910, 80, 1050, 102))
            self.assertTrue(after("g1", "f3").displaced(other))

    def test_split_moves_can_reformat_only_as_the_same_live_record(self):
        squares = [dict(role="Button", label=f"Square {file}{8-rank}",
                        at=(12+64*i, 40+64*rank, 76+64*i, 104+64*rank))
                   for rank in range(8) for i, file in enumerate("abcdefgh")]
        cells = [dict(role="Text", label="1.", at=(544, 36, 584, 62)),
                 dict(role="Button", label="e4", at=(584, 36, 662, 62)),
                 dict(role="Button", label="e5", at=(662, 36, 740, 62))]
        def board(*rows, status="Your turn"):
            return rig.Page(dict(role="Text", label=status, at=(0, 8, 92, 32)), *rows, *squares)
        def line(label, x=0):
            return dict(role="Text", label=label, at=(x, 36, x+196, 62))
        def bound():
            game = horizon.Match(board())
            game.square("e2")
            game.square("e4")
            self.assertTrue(game.advance(board(*cells), True, True))
            self.assertEqual(game.ply, 2)
            return game

        compact = line("1.e4 e5!")
        current = board(compact)
        game = bound()
        self.assertFalse(game.displaced(current))
        self.assertFalse(game.advance(current, False, True))
        self.assertFalse(game.verified)
        self.assertEqual(game.ply, 2)
        self.assertFalse(game.displaced(current))
        self.assertTrue(game.displaced(board(line("1.e4 c5"))))
        self.assertFalse(game.displaced(current))
        self.assertTrue(game.advance(board(line("1.e4 e5 2.Nf3 Nc6")), True, True))
        self.assertEqual(game.ply, 4)
        self.assertTrue(game.displaced(board(line("1.d4 d5 2.Nf3 Nc6"))))
        self.assertEqual(game.terminal(board(line("1.e4 e5 2.Nf3 Nc6"), status="Stalemate"), True), "Stalemate")

        partial, incomplete = board(compact), board(compact)
        partial.partial = True
        incomplete.rows.pop(len(incomplete.rows))
        for candidate in (partial, incomplete, board(compact, status=""), board(compact, status="Opponent's turn"),
                          board(compact, status="0-1"), board(line("1.e4 e5", 544)), board(line("1...e5")),
                          board(line("1.e4 c5")), board(line("1.e4 e5 2.Nf3")), board(compact, *cells),
                          board(compact, line("1...c5")), board(compact, line("1.e4 e5", 544)),
                          board(compact, line("Other game", 544)), board(compact, line("Your turn", 544))):
            game = bound()
            self.assertTrue(game.displaced(candidate), candidate.body[:3])
            self.assertFalse(game.advance(candidate, True, True))
            self.assertFalse(game.verified)
            self.assertFalse(game.terminal(candidate, True))

    def test_previous_game_cannot_advance_or_freeze_the_live_ply(self):
        start = self.board("Your turn", "2. Nf3 Nc6")
        game, progress = horizon.match(GAME, start, []), horizon.Progress(start)
        previous = self.board("Your turn", "2. Nf3 Nc6", "1-0")
        self.assertFalse(progress.update(previous, True, [], 0, game))
        self.assertFalse(game.verified)
        self.assertEqual(game.ply, 4)
        current = self.board("Black to move", "3. Bb5", "1-0")
        self.assertTrue(progress.update(current, True, [], 0, game))
        self.assertTrue(game.verified)
        self.assertEqual(game.ply, 5)

    def test_local_win_beside_previous_game(self):
        goal = GAME + " Tell me who won."
        game = horizon.match(goal, self.board("White to move", "2. Nf3 Nc6", ""), [])
        final = self.board("White won", "3. Bb5", "")
        self.assertEqual(game.terminal(final, True), "White won")
        self.assertEqual(game.terminal(final, False), "White won")
        result = game.result(dict(proof=[dict(shows="White won")]), final)
        self.assertEqual(horizon.report_match(result, goal, [])[0], "done")

    def test_previous_score_does_not_hide_the_same_score_on_the_live_board(self):
        goal = GAME + " Tell me the final score."
        game = horizon.match(goal, self.board("Your turn", "2. Nf3 Nc6", "1-0"), [])
        final = self.board("1-0", "3. Bb5", "1-0")
        self.assertEqual(game.terminal(final, True), "1-0")
        self.assertEqual(game.terminal(final, False), "1-0")
        self.assertEqual(game.result(dict(proof=[dict(shows="1-0")]), final), "1-0")

    def test_duplicate_scores_stay_bound_to_fresh_live_rows(self):
        old = self.board("Your turn\nScore: 1-0", "2. Nf3 Nc6", "0-1")
        game = horizon.match(GAME, old, [])
        final = self.board("1-0\nScore: 1-0", "3. Bb5", "0-1")
        self.assertIsNone(game.terminal(final, True))
        self.assertFalse(game.result(dict(proof=[dict(shows="1-0")]), final))

        game = horizon.match(GAME, self.board("Your turn", "2. Nf3 Nc6", "0-1"), [])
        self.assertEqual(game.terminal(final, True), "1-0")
        final.rows[1]["label"] = "Score: 1-0\n1-0"
        self.assertEqual(game.terminal(final, False), "1-0")
        self.assertFalse(game.result(dict(proof=[]), final))
        self.assertFalse(game.result(dict(proof=[dict(shows="0-1")]), final))
        moved = self.board("", "3. Bb5", "Score: 1-0\n1-0")
        self.assertFalse(game.terminal(moved, False))
        self.assertFalse(game.result(dict(proof=[dict(shows="1-0")]), moved))

    def test_a_stale_or_sidebar_draw_reason_cannot_qualify_the_live_score(self):
        goal = "Play chess and win or draw by stalemate"
        game = horizon.match(goal, self.board("Your turn", "2. Nf3 Nc6", "Draw by agreement"), [])
        w = self.board("Draw by stalemate\n1/2-1/2", "3. Bb5", "Draw by agreement")
        self.assertEqual(game.terminal(w, True), "1/2-1/2")
        self.assertEqual(game.evidence(w), {"1/2-1/2"})
        self.assertEqual(game.terminal(w, False), "1/2-1/2")
        self.assertEqual(game.evidence(w), {"1/2-1/2", "draw by stalemate"})
        self.assertEqual(horizon.score_result("1/2-1/2", goal, [], evidence=game.evidence(w))[0], "done")

        for start, live, previous in (("Your turn", "", "Draw by stalemate"),
                                      ("Your turn\nStalemate", "Draw by stalemate", "")):
            with self.subTest(start=start, previous=previous):
                game = horizon.match(goal, self.board(start, "2. Nf3 Nc6", previous), [])
                w = self.board("1/2-1/2\n" + live, "3. Bb5", previous)
                self.assertEqual(game.terminal(w, True), "1/2-1/2")
                self.assertEqual(game.terminal(w, False), "1/2-1/2")
                self.assertEqual(game.evidence(w), {"1/2-1/2"})
                self.assertNotEqual(horizon.score_result("1/2-1/2", goal, [], evidence=game.evidence(w))[0], "done")

    def test_a_previous_game_moving_into_the_board_column_is_not_a_result_or_progress(self):
        goal = GAME + " Tell me who won."
        for previous in ("1-0", ""):
            for moved in (self.board("", "", "1-0", previous_x=120),
                          self.board("1-0", "23. Rxd8+ Kxd8"), self.board("1-0", "")):
                with self.subTest(previous=previous, moved=moved.body):
                    game = horizon.match(goal, self.board("Your turn", "3. Bb5", previous), [])
                    for acted in (True, False):
                        self.assertFalse(game.advance(moved, acted, True))
                        self.assertFalse(game.verified)
                        self.assertEqual(game.ply, 5)
                        self.assertFalse(game.terminal(moved, acted))
                        self.assertFalse(game.result(dict(proof=[dict(shows="1-0")]), moved))
                        self.assertFalse(game.evidence(moved))
                    current = self.board("White to move", "3. Bb5 a6", "1-0")
                    self.assertTrue(game.advance(current, False, True))
                    self.assertEqual(game.ply, 6)
                    final = self.board("1-0", "4. Ba4")
                    self.assertEqual(game.terminal(final, False), "1-0")
                    self.assertEqual(game.result(dict(proof=[dict(shows="1-0")]), final), "1-0")

    def test_reformatted_history_cannot_claim_a_result(self):
        for previous in ("23...Kxd8", "23... Kxd8!", "23. Rxd8+", "22. Rd1 Rd8 23. Rxd8+ Kxd8"):
            with self.subTest(previous=previous):
                start = self.board("Your turn", "3. Bb5", "0-1")
                game = horizon.match(GAME, start, [])
                moved = self.board("1-0", previous)
                self.assertTrue(game.displaced(moved))
                self.assertFalse(game.terminal(moved, True))
                self.assertFalse(game.result(dict(proof=[dict(shows="1-0")]), moved))
                self.assertEqual(game.terminal(self.board("0-1", "3...a6"), False), "0-1")

    def test_same_tab_restart_cannot_replace_the_live_game(self):
        for replacement in ("1. e4", "3. Nc3", "3. Nc3 a6"):
            with self.subTest(replacement=replacement):
                game = horizon.match(GAME, self.board("Your turn", "3. Bb5"), [])
                self.assertTrue(game.displaced(self.board("Your turn", replacement)))
                self.assertTrue(game.displaced(self.board("", "")))
                self.assertFalse(game.advance(self.board("1-0", replacement), True, True))
                self.assertFalse(game.verified)
                self.assertEqual(game.ply, 5)
                self.assertFalse(game.terminal(self.board("1-0", replacement), False))
                self.assertFalse(game.displaced(self.board("Your turn", "3. Bb5!")))
                self.assertEqual(game.terminal(self.board("0-1", "3. Bb5 a6"), False), "0-1")

    def test_shared_opening_and_a_growing_move_list_still_belong_to_the_board(self):
        game = horizon.match(GAME, self.board("Your turn", "1. e4 e5 2. Nf3 Nc6 3. Bb5", "0-1"), [])
        self.assertTrue(game.advance(self.board("Black to move", "1. e4 e5 2. Nf3 Nc6 3. Bb5 a6", "0-1"), True, True))
        self.assertTrue(game.verified)
        self.assertFalse(game.displaced(self.board("Your turn", "3...a6")))
        self.assertEqual(game.terminal(self.board("0-1", "4. Ba4"), False), "0-1")

    def test_history_appearing_during_play_cannot_displace_the_current_game(self):
        game = horizon.match(GAME, self.board("Your turn", "2. Nf3 Nc6"), [])
        self.assertTrue(game.advance(self.board("Black to move", "3. Bb5", "White won"), True, True))
        shifted = self.board("White won", "23. Rxd8+ Kxd8")
        self.assertFalse(game.advance(shifted, False, True))
        self.assertFalse(game.verified)
        self.assertEqual(game.ply, 5)
        self.assertFalse(game.result(dict(expect=[dict(shows="White won")]), shifted))
        self.assertFalse(game.terminal(shifted, False))

    def test_confirmation_cannot_follow_a_result_into_the_next_column(self):
        # The two panels are 140 pixels wide with an eight-pixel gutter.
        start = self.board("Your turn", "2. Nf3 Nc6", "", previous_x=268)
        first = self.board("White won", "3. Bb5", "", previous_x=268)
        reread = self.board("", "3. Bb5", "White won", previous_x=268)
        game = horizon.match(GAME + " Tell me who won.", start, [])
        self.assertEqual(game.terminal(first, True), "White won")
        self.assertFalse(game.terminal(reread, False))
        self.assertFalse(game.result(dict(proof=[dict(shows="White won")]), reread))


class WindowEdits(unittest.TestCase):
    def test_an_answer_cannot_stand_in_for_a_verified_count(self):
        for writes, changed in ((0, False), (1, False), (2, True), (2, False)):
            with self.subTest(writes=writes, changed=changed):
                w = rig.Page(dict(role="Edit", label="Summary", value="Draft"))
                def write(row, value):
                    w.did.append(value)
                    row["value"] = value
                w.set = write
                def plan(_):
                    if len(w.did) < writes:
                        return [dict(do="set", id=1, value=" Ada", add=True), dict(do="look")]
                    if changed:
                        def read():
                            w.rows[1]["value"] = "Replaced"
                            return w
                        w.read = read
                    return [dict(do="answer", say="Appended Ada twice.")]
                p, d = planner(w, plan)
                result = p.run("Append Ada to Summary twice.", w, pilot.LOCAL_TURNS, d)
                self.assertEqual(w.did, ["Draft Ada", "Draft Ada Ada"][:writes])
                if writes == 2 and not changed:
                    self.assertEqual((result["status"], result["say"]), ("answer", "Appended Ada twice."))
                else:
                    self.assertEqual(result["status"], "unproven", result["say"])
                    self.assertNotIn("Appended Ada twice.", result["say"])
                    self.assertNotIn("proof", result)
        p, d = planner(w, lambda _: [dict(do="answer", say="Two.")])
        answer = p.run('How many times does "Append Ada to Summary twice" ask for?', w, pilot.LOCAL_TURNS, d)
        self.assertEqual((answer["status"], answer["say"]), ("answer", "Two."))

    def test_an_answer_does_not_prove_a_quoted_or_multifield_append(self):
        for goal in ('Please append “Trip to Paris” twice to the Summary.',
                     'Append Ada once to Summary and twice to Notes, please.'):
            with self.subTest(goal=goal):
                w = rig.Page(dict(role="Edit", label="Summary", value="Draft"))
                p, d = planner(w, lambda _: [dict(do="answer", say="All added.")])
                result = p.run(goal, w, pilot.LOCAL_TURNS, d)
                self.assertEqual(result["status"], "unproven", result)
                self.assertNotIn("All added.", result["say"])
                self.assertFalse(w.did)

    def test_stop_during_answer_readback_stays_stopped(self):
        w = rig.Page(dict(role="Edit", label="Summary", value="Draft"))
        def write(row, value):
            w.did.append(value)
            row["value"] = value
        w.set = write
        def plan(_):
            if not w.did:
                return [dict(do="set", id=1, value=" Ada", add=True), dict(do="look")]
            def cancelled():
                raise pilot.Halt()
            w.read = cancelled
            return [dict(do="answer", say="All added.")]
        p, d = planner(w, plan)
        result = p.run("Append Ada to Summary once.", w, pilot.LOCAL_TURNS, d)
        self.assertEqual((result["status"], result["say"]), ("stopped", ""))
        self.assertEqual(w.did, ["Draft Ada"])

    def test_two_verified_histories_cannot_prove_a_single_named_destination(self):
        goal = "Append Ada to Summary once."
        step = dict(do="set", id=1, value=" Ada", add=True)
        def action(hwnd):
            w = rig.Page(dict(role="Edit", label="Summary", value="Draft"), at=dict(window_id=hwnd, pid=25))
            p = horizon.Progress(w)
            prior = p.before(w, step, goal, "")
            self.assertFalse(p.already_inserted(goal, step, prior, []))
            w.rows[1]["value"] = "Draft Ada"
            self.assertTrue(p.verified_edits(w))
            return w, p
        one, left = action(7)
        two, right = action(9)
        left.field_edits.update(right.field_edits)
        self.assertFalse(left.verified_edits(one, lambda where: two))

    def test_one_named_destination_does_not_move_to_a_different_window(self):
        for mode in ("visited", "beside", "duplicate", "literal", "unique"):
            with self.subTest(mode=mode):
                def make(n, label):
                    w = rig.Page(dict(role="Edit", label=label, value="Draft"), title="Editor",
                                 url=f"https://practice.invalid/{n}", at=dict(window_id=n, pid=25))
                    def write(row, value):
                        w.did.append(value)
                        w.rows = {1: dict(row, value=value)}
                    w.set = write
                    return w
                other = make(9, "Summary" if mode in ("duplicate", "literal") else "Summary field")
                selected = make(7, "Summary field" if mode == "literal" else "Summary")
                goal = "Append Ada to the Summary field once."
                if mode == "duplicate":
                    goal = "Append Ada to Summary once."
                start = other if mode in ("visited", "duplicate") else selected
                add = dict(do="set", id=1, value=" Ada", add=True)
                def plan(_):
                    n = len(p.brain.prompts)
                    if mode == "duplicate" and n == 1:
                        return [dict(add), dict(do="look")]
                    if n == (2 if mode == "duplicate" else 1):
                        go = [dict(do="window", window=1)] if start is other else []
                        return go + [dict(add), dict(do="look")]
                    return [dict(do="done", expect=[dict(id=1, value="Draft Ada")])]
                p, d = planner(start, plan)
                d.known = Mock(side_effect=AssertionError("must not probe unrelated windows"))
                if mode != "unique":
                    windows = {1: selected} if start is other else {2: other}
                    beside = lambda *_: ("Window 1 is the editor. Window 2 is the other editor.\n" +
                                         next(iter(windows.values())).describe(), windows)
                    p.host = Fake(owner=lambda do: None, across=Fake(beside=beside, more=lambda *a, **kw: ""))
                result = p.run(goal, start, pilot.LOCAL_TURNS, d)
                allowed = mode in ("literal", "unique")
                self.assertEqual(other.did, ["Draft Ada"] if mode == "duplicate" else [])
                self.assertEqual(selected.did, ["Draft Ada"] if allowed else [])
                self.assertEqual(result["status"], "done" if allowed else "ask", result["say"])
                if not allowed:
                    self.assertIn("Which window and field", result["say"])
                d.known.assert_not_called()

    def test_counted_additions_are_checked_again_in_their_own_windows(self):
        for changed in ("", "value", "owner", "closed", "private", "page", "stop"):
            with self.subTest(changed=changed):
                def make(n, label):
                    w = rig.Page(dict(role="Edit", label=label, value="Draft"), title=label,
                                 url=f"https://practice.invalid/{label}", at=dict(window_id=n, pid=25))
                    def write(row, value):
                        w.did.append(value)
                        w.rows = {1: dict(row, value=value)}
                    w.set = write
                    return w
                one, two = make(7, "Summary"), make(9, "Notes")
                windows, seen = {1: one, 2: two}, []
                add = dict(do="set", id=1, value=" Ada", add=True)
                def plan(_):
                    turn = len(p.brain.prompts)
                    if turn == 1:
                        return [dict(add), dict(do="look")]
                    if turn in (2, 3):
                        return [dict(do="window", window=2), dict(add), dict(do="look")]
                    check = make(7, "Summary")
                    check.rows = {1: dict(one.rows[1])}
                    if changed == "owner":
                        check.at["pid"] = 26
                    def read():
                        seen.append("read")
                        if changed == "private":
                            raise pilot.Private("private window")
                        if changed == "value":
                            check.rows[1]["value"] = "Draft"
                        if changed == "page":
                            check.url += "/elsewhere"
                        if changed == "stop":
                            p.halted = True
                        return check
                    check.read = read
                    d.known = {7: None if changed == "closed" else check, 9: two}.get
                    return [dict(do="window", window=2), dict(do="done", expect=[dict(id=1, value="Draft Ada Ada")])]
                p, d = planner(one, plan)
                d.known = {7: one, 9: two}.get
                beside = lambda *args: ("Window 1 is Summary. Window 2 is Notes.\n" + two.describe(), windows)
                p.host = Fake(owner=lambda do: None, across=Fake(beside=beside, more=lambda *a, **kw: ""))
                r = p.run("Append Ada once to Summary and twice to Notes.", one, pilot.LOCAL_TURNS, d)
                self.assertEqual(one.did, ["Draft Ada"])
                self.assertEqual(two.did, ["Draft Ada", "Draft Ada Ada"])
                self.assertEqual(r["status"], "stopped" if changed == "stop" else "unproven" if changed else "done", r["say"])
                self.assertEqual(seen, [] if changed in ("closed", "owner") else ["read"])
                if changed:
                    self.assertNotIn("proof", r)

    def test_append_in_editor_then_return_to_transcript(self):
        lines = [f" Line {i}." for i in range(1, 11)]
        for changing, ignored in ((False, False), (True, False), (True, True)):
            with self.subTest(changing=changing, ignored=ignored):
                source = rig.Page(dict(role="Text", label="Transcript"), text="".join(lines),
                                  title="Transcript", url="https://practice.invalid/transcript")
                editor = rig.Page(dict(role="Edit", label="Caption", value="Draft"), title="Editor",
                                  url="https://practice.invalid/editor", at=dict(window_id=9, pid=1))
                document = "Draft"
                def write(row, value):
                    nonlocal document
                    editor.did.append(value)
                    if not ignored:
                        document = value
                    if changing:
                        source.rows[1]["label"] = f"Transcript line {len(editor.did)}"
                def read():
                    # Only a fresh look at the editor reveals whether the write landed.
                    editor.rows = {1: dict(editor.rows[1], value=document)}
                    return editor
                editor.set = write
                editor.read = editor.recent = editor.steady = editor.filled = read
                expected = "Draft" + "".join(lines)
                def plan(prompt):
                    n = len(p.brain.prompts) - 1
                    if n == len(lines):
                        return [dict(do="window", window=2), dict(do="done", expect=[dict(id=1, value=expected)])]
                    return [dict(do="window", window=2), dict(do="set", id=1, add=True, value=lines[n]),
                            dict(do="window", window=1), dict(do="look")]
                p, desktop = planner(source, plan)
                windows = {1: source, 2: editor}
                desktop.known = {w.at["window_id"]: w for w in windows.values()}.get
                beside = lambda *args: ("Window 1 is the transcript. Window 2 is the editor.\n" + editor.describe(), windows)
                p.host = Fake(owner=lambda do: None, across=Fake(beside=beside, more=lambda *a, **kw: ""))
                with patch.object(horizon, "PATIENCE", 4), patch.object(horizon, "MOST", 7):
                    r = p.run("Append each transcript line to Caption in the editor.", source, pilot.LOCAL_TURNS, desktop)
                self.assertFalse(source.did)
                if ignored:
                    self.assertEqual(document, "Draft")
                    self.assertGreater(len(editor.did), 0)
                    self.assertLessEqual(r["calls"], 7)
                    self.assertIn(r["status"], ("ask", "unverified"), r["say"])
                else:
                    self.assertEqual((r["status"], len(editor.did)), ("done", len(lines)), r["say"])
                    self.assertEqual(editor.did, ["Draft" + "".join(lines[:i]) for i in range(1, len(lines) + 1)])
                    self.assertEqual(editor.rows[1]["value"], expected)


class CanvasGuides(unittest.TestCase):
    def advances(self, direction, positions, *, acted=True):
        import numpy as np

        def frame(at):
            image = np.full((960, 1280, 3), 224, np.uint8)
            image[50:850, 99:1100] = 210
            if direction == "vertical":
                image[70:810, at:at + 2] = 0
            else:
                image[at:at + 2, 120:1080] = 0
            return image

        w = Fake(at=dict(window_id=7, pid=1), title="Drawing", rows={}, canvas=(0, 0, 1280, 960),
                 sight=Fake(image=frame(positions[0])))
        progress = horizon.Progress(w)
        receipt = ["Nudge guide"] if acted else []
        if acted:
            # Exhaust the one credit for a new result before moving the guide.
            progress.update(w, True, receipt, 0)
        credits = []
        for at in positions[1:]:
            w.sight.image = frame(at)
            credits.append(progress.update(w, acted, receipt, 0))
        return credits

    def test_two_pixel_guide_advances_on_and_between_sample_points(self):
        for direction in ("vertical", "horizontal"):
            for start in (120, 122):
                with self.subTest(direction=direction, start=start):
                    positions = [start + 20 * i for i in range(13)]
                    self.assertEqual(self.advances(direction, positions), [True] * 12)

    def test_stationary_oscillating_and_unrequested_guide_motion(self):
        self.assertEqual(self.advances("vertical", [120] * 13), [False] * 12)
        self.assertEqual(self.advances("horizontal", [120, 140] * 6 + [120]), [True] + [False] * 11)
        self.assertEqual(self.advances("vertical", range(120, 380, 20), acted=False), [False] * 12)


class Finished(BaseException):
    pass


class Orders(queue.Queue):
    """Shorten only the wait for the next local event."""
    def get(self, block=True, timeout=None):
        item = super().get(block, .02 if timeout is not None else None)
        if item is None:
            raise Finished()
        return item


def session(w, plan):
    s = app.Session.__new__(app.Session)
    s.terppilot, s.desktop = planner(w, plan)
    s.lane, s.jobs, s.epoch, s.state = threading.RLock(), Orders(), 1, "live"
    s.alone, s.goes_on, s.pending, s.active, s.pondering, s.hush = True, False, None, None, False, False
    s.last, s.head, s.asked, s.goals, s.answered, s.ringing = None, None, (0., 0.), 0, 0., False
    s.forget()
    s.voice = Fake(hush=lambda: None)
    s.ears = Fake(talking=False)
    s.dictation = Fake(on=False, drop=lambda: None)
    s.pushed, s.records, s.failures = [], [], []
    s.host = Fake(addons={}, busy=lambda: False, shown=0, noted=lambda *a: None, stop=lambda **k: None)
    s.push, s.log = lambda **m: s.pushed.append(m), lambda event, **k: s.records.append((event, k))
    s.tell = s.speak = s.look_on = s.done_quietly = s.rests = s.refresh = lambda *a: None
    s.rung = s.beside = s.called_off = s.moded = lambda *a: False
    s.mode = ""
    def carry_out():
        try:
            s.carry_out()
        except Finished:
            return
        except Exception as e:
            s.failures.append(e)
    s.worker = threading.Thread(target=carry_out, daemon=True)
    s.worker.start()
    return s


class ChessReminders(unittest.TestCase):
    def setUp(self):
        from datetime import datetime
        self.now = datetime(2031, 3, 11, 11).timestamp()
        clock = Fake(**vars(time))
        clock.time = lambda: self.now
        for module in (horizon, pilot, app, app.pc, app.when):
            self.enterContext(patch.object(module, "time", clock))
        self.step = {"at": "12:00", "on": "2031-03-11", "for": "Chess result: Stalemate"}
        self.expected = app.when.row(self.step, self.now)

    def test_only_the_approved_result_of_this_board_can_be_scheduled(self):
        for case in ("yes", "no", "other game", "partial", "stop", "changed result", "too late", "write failed"):
            with self.subTest(case=case), patch.object(self, "now", self.now):
                w = Stage(True)
                w.title = "Chess"
                w.mark("Your turn")
                dispatched, asked, read, saved = [], [], [], []

                def plan(text):
                    if not w.did:
                        return [{"do": "timer", "at": "12:00", "for": "Chess result: White won"}, *play(w)]
                    return [dict(do="done", say="White won and I scheduled it!", expect=[dict(shows="Stalemate")])]

                def click(row):
                    w.did.append(row["label"])
                    w.mark("Stalemate")

                def reread():
                    read.append(True)
                    if case == "other game":
                        w.url = "https://practice.invalid/another"
                    if case == "changed result":
                        w.mark("White won by checkmate")
                    if case == "partial":
                        w.partial = True
                    if case == "stop":
                        p.halted = True
                    return w

                def approve(what, chosen):
                    asked.append((w.words, what.lower()))
                    w.read = reread       # the cached view still shows the approved game
                    if case == "too late":
                        self.now = self.expected["at"]
                    return case != "no"

                def save(step, expected):
                    saved.append((dict(step), dict(expected), bool(read)))
                    return case != "write failed"

                w.click = click
                p, d = planner(w, plan)
                p.services["timer"] = lambda step, page: dispatched.append(step)
                p.approve, p.save_game_reminder = approve, save
                got = p.run("Play chess, then tell me the result at noon", w, pilot.LOCAL_TURNS, d)
                self.assertEqual(dispatched, [])
                self.assertEqual(w.did, ["Square " + PLAY[0]])
                self.assertEqual(len(p.brain.prompts), 2)
                self.assertEqual(len(asked), 1, got)
                self.assertEqual(asked[0][0], "Stalemate")
                for part in self.step.values():
                    self.assertIn(part.lower(), asked[0][1])
                self.assertNotIn("white won", asked[0][1])
                self.assertEqual(saved, [(self.step, self.expected, True)] if case in ("yes", "write failed") else [])
                said = got["say"].lower()
                self.assertNotIn("white won", said)
                if case == "yes":
                    self.assertEqual(got["status"], "done", got)
                    self.assertIn("reminder", said)
                    self.assertNotRegex(said, r"stalemate|draw")
                else:
                    self.assertIn(got["status"], ("unproven", "stopped"), got)
                    self.assertNotRegex(said, r"i (?:saved|scheduled|set)\b")

    def test_opening_the_board_keeps_the_original_noon_request(self):
        for expired in (False, True):
            with self.subTest(expired=expired), patch.object(self, "now", self.now):
                w, board = Stage(), Stage(True)
                w.title, w.url = "Home", "https://practice.invalid/home"
                w.rows[1]["label"] = "Games"
                events, questions = [], []

                def click(row):
                    w.did.append(row["label"])
                    if len(w.did) == 1:
                        self.now = self.expected["at"] + (1 if expired else -60)
                        w.title, w.url, w.rows = "Chess", board.url, board.rows
                        w.mark("Your turn")
                    else:
                        w.mark("Stalemate")

                def plan(text):
                    if not w.did:
                        return [dict(do="click", id=1), dict(do="look")]
                    if len(w.did) == 1:
                        # A timer suggested *after* navigation is still premature.
                        return [{"do": "timer", "at": "12:00", "for": "White won"}, *play(board)]
                    events.append(("proof", w.words))
                    return [dict(do="done", expect=[dict(shows="Stalemate")])]

                def approve(what, chosen):
                    events.append(("approve", w.words))
                    questions.append(what.lower())
                    return True

                def save(step, expected):
                    events.append(("save", dict(step), dict(expected)))
                    return True

                w.click = click
                p, d = planner(w, plan)
                p.services["timer"] = lambda step, page: events.append(("dispatch", step))
                p.approve, p.save_game_reminder = approve, save
                got = p.run("Play chess, then tell me the result at noon", w, pilot.LOCAL_TURNS, d)
                self.assertEqual(w.did, ["Games", "Square " + PLAY[0]], got)
                self.assertEqual(events, [("proof", "Stalemate")] + ([] if expired else [
                    ("approve", "Stalemate"), ("save", self.step, self.expected)]), got)
                if expired:
                    self.assertEqual(got["status"], "unproven", got)  # no rollover to tomorrow
                else:
                    for part in self.step.values():
                        self.assertIn(part.lower(), questions[0])
                    self.assertEqual(got["status"], "done", got)
                    self.assertIn("reminder", got["say"].lower())
                    self.assertNotRegex(got["say"].lower(), r"stalemate|draw|white won")

    def test_an_extra_timer_must_be_a_complete_independent_request(self):
        prefix = "Play chess, tell me the result at noon, and "
        for tail in ("set an alarm for 15:00", "set an alarm for 3 pm", "remind me at 3 pm to call Sam",
                     "set a reminder for 3 pm to call Sam"):
            detail = horizon.FollowUp(prefix + tail)
            self.assertTrue(horizon.chess(prefix + tail, None, []), tail)
            expected = {"alarm": True} if "alarm" in tail else {"for": "to call Sam"}
            step = dict(expected, at="15:00", on=self.step["on"])
            self.assertEqual(detail.separate, (step, app.when.row(step, self.now)), tail)
            self.assertEqual(detail.reminder("Stalemate"), (self.step, self.expected))
            self.assertTrue(detail.covers(tail))
            self.assertFalse(detail.covers("end the game now"))
        for tail in ("set an alarm for 3", "set an alarm for 13 pm", "don't set an alarm for 3 pm",
                     "set an alarm for 3 pm if I win", "set an alarm for 3 pm and another at 4 pm",
                     "remind me at 3 pm to call Sam if I win", "remind me at 3 pm to report the score",
                     "remind me at 3 pm to stop playing", 'type "set an alarm for 3 pm"'):
            self.assertIsNone(horizon.FollowUp(prefix + tail).separate, tail)
        for condition in ("If I win", "After the game ends", "Once it's over", "When the game ends", "Only then"):
            task = f"Play chess. {condition}, then tell me the result at noon and set an alarm for 3 pm."
            self.assertIsNone(horizon.FollowUp(task).separate, task)
        self.assertFalse(horizon.chess("Play chess until noon, tell me the result at noon, and set an alarm for 3 pm", None, []))

    def test_a_report_window_does_not_swallow_a_separate_exact_reminder(self):
        step = {"at": "15:00", "on": self.step["on"], "for": "to call Sam"}
        for when in ("after noon", "before noon", "by noon", "at noon"):
            with self.subTest(when=when):
                goal = f"Play chess, tell me the result {when}, and remind me at 3 pm to call Sam."
                w = Stage(True)
                w.title = "Chess"
                w.mark("Your turn")
                w.click = lambda row: (w.did.append(row["label"]), w.mark("Stalemate"))
                p, d = planner(w, lambda _: [dict(do="done", expect=[dict(shows="Stalemate")])] if w.did else play(w))
                p.approve, p.save_game_reminder = Mock(return_value=True), Mock(return_value=True)
                got = p.run(goal, w, pilot.LOCAL_TURNS, d)
                self.assertEqual(w.did, ["Square " + PLAY[0]], got)
                self.assertIn("15:00", got["say"], got)
                self.assertIn(step["for"], p.approve.call_args_list[0].args[0])
                self.assertEqual(p.save_game_reminder.call_args_list[0].args, (step, app.when.row(step, self.now)))
                exact = when == "at noon"
                self.assertEqual(p.approve.call_count, 1 + exact)
                self.assertEqual(p.save_game_reminder.call_count, 1 + exact)
                self.assertEqual(got["status"], "done" if exact else "unproven", got)
                self.assertEqual("12:00" in got["say"], exact)

    def test_private_reminder_labels_never_reach_approval_or_storage(self):
        private = ("to enter PIN 1234", "to use password sample0000", "to use verification code 123456")
        for label in (*private, "to call Sam", "to pick up groceries"):
            with self.subTest(label=label):
                s, w = self.session(), Stage(True)
                w.title = "Chess"
                w.mark("Your turn")
                goal = "Play chess, tell me the result at noon, and remind me at 3 pm " + label
                step = {"at": "15:00", "on": self.step["on"], "for": label}
                row = app.when.row(step, self.now)
                p, d = planner(w, lambda _: [dict(do="fail", say="No game available.")])
                p.approve = Mock(return_value=True)
                p.save_game_reminder = Mock(wraps=s.save_game_reminder)
                got = p.run(goal, w, pilot.LOCAL_TURNS, d)
                if label in private:
                    p.approve.assert_not_called()
                    p.save_game_reminder.assert_not_called()
                    self.assertNotIn(label.split()[-1], got["say"])
                    self.assertIs(s.save_game_reminder(step, row), False)
                    self.assertEqual(s.timers.list, [])
                    self.assertFalse(s.timers.path.exists())
                else:
                    p.approve.assert_called_once()
                    self.assertIn(label, p.approve.call_args.args[0])
                    p.save_game_reminder.assert_called_once_with(step, row)
                    self.assertEqual(json.loads(s.timers.path.read_bytes()), [row])

    def test_after_the_game_does_not_authorize_an_early_alarm(self):
        goal = "Play chess. After the game ends, tell me the result at noon and set an alarm for 3 pm."
        w = Stage(True)
        w.title = "Chess"
        w.mark("Your turn")
        def plan(text):
            if not w.did:
                return [dict(do="timer", at="15:00", alarm=True), *play(w)]
            return [dict(do="fail", say="The game is still in progress.")]
        p, d = planner(w, plan)
        p.services["timer"] = Mock(return_value="")
        p.approve, p.save_game_reminder = Mock(return_value=True), Mock(return_value=True)
        got = p.run(goal, w, pilot.LOCAL_TURNS, d)
        self.assertEqual(w.did, ["Square " + PLAY[0]], got)
        p.services["timer"].assert_not_called()
        p.approve.assert_not_called()
        p.save_game_reminder.assert_not_called()
        self.assertNotEqual(got["status"], "done")

    def test_only_a_saved_alarm_is_reported_after_stop(self):
        for approved in (True, False):
            with self.subTest(approved=approved):
                w = Stage(True)
                w.title = "Chess"
                w.mark("Your turn")
                def stop(text):
                    p.halted = True
                    return [dict(do="look")]
                p, d = planner(w, stop)
                p.approve, p.save_game_reminder = Mock(return_value=approved), Mock(return_value=True)
                got = p.run("Play chess, tell me the result at noon, and set an alarm for 3 pm", w, pilot.LOCAL_TURNS, d)
                p.approve.assert_called_once()
                self.assertEqual(got["status"], "stopped", got)
                self.assertEqual(bool(got.get("report")), approved)
                self.assertEqual("15:00" in got["say"], approved)
                if approved:
                    step = dict(at="15:00", on=self.step["on"], alarm=True)
                    p.save_game_reminder.assert_called_once_with(step, app.when.row(step, self.now))
                else:
                    p.save_game_reminder.assert_not_called()

    def test_a_saved_alarm_survives_a_planner_error_or_late_correction(self):
        for error in (True, False):
            with self.subTest(error=error):
                w = Stage(True)
                w.title = "Chess"
                w.mark("Your turn")
                w.click = lambda row: (w.did.append(row["label"]), w.mark("Stalemate"))
                correction = [] if error else ["Play chess"]
                def late():
                    return correction.pop() if correction and p.brain.prompts else ""
                def plan(text):
                    if error:
                        raise RuntimeError("planner unavailable")
                    return [dict(do="done", expect=[dict(shows="Stalemate")])] if w.did else play(w)
                p, d = planner(w, plan)
                p.approve, p.save_game_reminder = Mock(return_value=True), Mock(return_value=True)
                goal = "Play chess, tell me the result at noon, and set an alarm for 3 pm"
                got = p.run(goal, w, pilot.LOCAL_TURNS, d, late=late)
                step = dict(at="15:00", on=self.step["on"], alarm=True)
                p.save_game_reminder.assert_called_once_with(step, app.when.row(step, self.now))
                self.assertIn("15:00", got["say"])
                self.assertFalse(got.get("untouched"), got)
                if error:
                    self.assertEqual((got["status"], len(p.brain.prompts)), ("error", 1))
                else:
                    self.assertFalse(correction)
                    self.assertNotIn("12:00", got["say"])

    def test_expiry_during_alarm_approval_cannot_move_it_to_tomorrow(self):
        w = Stage(True)
        w.title = "Chess"
        w.mark("Your turn")
        w.click = lambda row: (w.did.append(row["label"]), w.mark("Stalemate"))
        p, d = planner(w, lambda _: [dict(do="done", expect=[dict(shows="Stalemate")])] if w.did else play(w))
        def agree(what, selected):
            if "11:30" in what:
                self.assertEqual(w.did, [])
                self.now += 1801
            return True
        p.approve, p.save_game_reminder = agree, Mock(return_value=True)
        got = p.run("Play chess, tell me the result at noon, and set an alarm for 11:30 am", w, pilot.LOCAL_TURNS, d)
        p.save_game_reminder.assert_called_once_with(self.step, self.expected)
        self.assertEqual(got["status"], "unproven", got)
        self.assertIn("alarm", got["say"])
        self.assertIn("12:00", got["say"])

    def test_alarm_and_chess_result_each_need_their_own_approval_and_receipt(self):
        goal = "Play chess, tell me the result at noon, and set an alarm for 3 pm"
        alarm = dict(at="15:00", on=self.step["on"], alarm=True)
        rows = {"12:00": (self.step, self.expected), "15:00": (alarm, app.when.row(alarm, self.now))}
        for prefix, decline, failed in (("", "", ""), ("then ", "", ""), ("", "12:00", ""), ("", "15:00", ""),
                                       ("", "", "12:00"), ("", "", "15:00")):
            with self.subTest(prefix=prefix, decline=decline, failed=failed):
                w, board = Stage(), Stage(True)
                w.title, w.url = "Home", "https://practice.invalid/home"
                w.rows[1]["label"] = "Games"
                dispatched, asked, attempts, proof = [], [], [], []

                def click(row):
                    w.did.append(row["label"])
                    if len(w.did) == 1:
                        w.title, w.url, w.rows = "Chess", board.url, board.rows
                        w.mark("Your turn")
                    else:
                        w.mark("Stalemate")

                def plan(text):
                    if not w.did:
                        return [dict(do="click", id=1), dict(do="look")]
                    if len(w.did) == 1:
                        return [{"do": "timer", "at": "12:00", "for": "Chess result: White won"},
                                dict(do="timer", at="15:00", alarm=True), *play(board)]
                    proof.append(w.words)
                    return [dict(do="done", say="White won and both are set!", expect=[dict(shows="Stalemate")])]

                def approve(what, chosen):
                    times = [at for at in rows if at in what]
                    self.assertEqual(len(times), 1, what)
                    self.assertNotIn("white won", what.lower())
                    if times[0] == "12:00":
                        self.assertIn("Stalemate", proof)
                    else:
                        self.assertFalse(w.did, "A separate alarm must not wait for the game.")
                    asked.append(times[0])
                    return times[0] != decline

                def save(step, expected):
                    attempts.append((dict(step), dict(expected), step["at"] in asked))
                    return step["at"] != failed

                w.click = click
                p, d = planner(w, plan)
                p.services["timer"] = lambda step, page: dispatched.append(step)
                p.approve, p.save_game_reminder = approve, save
                got = p.run(goal.replace("tell me", prefix + "tell me"), w, pilot.LOCAL_TURNS, d)
                self.assertEqual(w.did, ["Games", "Square " + PLAY[0]], got)
                self.assertEqual(dispatched, [])
                self.assertCountEqual(asked, rows.keys())
                self.assertCountEqual(attempts, [(*row, True) for at, row in rows.items() if at != decline])
                self.assertEqual(got["status"], "unproven" if decline or failed else "done", got)
                self.assertNotIn("white won", got["say"].lower())
                for at in rows.keys() - {decline, failed}:
                    self.assertIn(at, got["say"])

    def session(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        s = app.Session.__new__(app.Session)
        s.lane = threading.RLock()
        s.terppilot = Fake(halted=False, gone=lambda: False, past=None)
        folder = self.enterContext(TemporaryDirectory(dir=SCRATCH))
        s.timers = app.pc.Timers(Path(folder) / "timers.json", self.fail, waits=True)
        self.addCleanup(app.pc.k.CloseHandle, s.timers.poke)
        self.addCleanup(s.timers.alarm.close)
        self.addCleanup(s.timers.close)
        return s

    def test_saving_twice_leaves_one_active_persisted_result(self):
        s = self.session()
        for _ in range(2):
            self.assertIs(s.save_game_reminder(self.step, self.expected), True)
            self.assertEqual(s.timers.list, [self.expected])
            self.assertEqual(json.loads(s.timers.path.read_bytes()), [self.expected])
        self.assertFalse(s.timers.thread.is_alive())

    def test_only_a_plain_persisted_alarm_can_join_the_result_reminder(self):
        s = self.session()
        alarm = dict(at="15:00", on=self.step["on"], alarm=True)
        expected = app.when.row(alarm, self.now)
        self.assertIs(s.save_game_reminder(self.step, self.expected), True)
        for invalid in (dict(alarm, alarm=False), {**alarm, "for": "Chess result: White won"}):
            self.assertIs(s.save_game_reminder(invalid, app.when.row(invalid, self.now)), False)
        with patch.object(s.timers, "write", side_effect=app.pc.Trouble("disk full")) as write:
            self.assertIs(s.save_game_reminder(alarm, expected), False)
            write.assert_called_once()
        self.assertEqual(s.timers.list, [self.expected])
        self.assertEqual(json.loads(s.timers.path.read_bytes()), [self.expected])
        for _ in range(2):
            self.assertIs(s.save_game_reminder(alarm, expected), True)
        self.assertCountEqual(s.timers.list, [self.expected, expected])
        self.assertCountEqual(json.loads(s.timers.path.read_bytes()), [self.expected, expected])
        self.assertFalse(s.timers.thread.is_alive())

    def test_a_failed_write_leaves_the_previous_timers_alone(self):
        s = self.session()
        old = s.timers.set({"at": "11:30", "for": "Lunch"})
        with patch.object(s.timers, "write", side_effect=app.pc.Trouble("disk full")) as write:
            self.assertIs(s.save_game_reminder(self.step, self.expected), False)
            write.assert_called_once()
        self.assertEqual(s.timers.list, [old])
        self.assertEqual(json.loads(s.timers.path.read_bytes()), [old])

    def test_neither_the_file_nor_the_active_list_alone_is_a_receipt(self):
        s = self.session()
        s.timers.changed = lambda: s.timers.list.clear()
        self.assertIs(s.save_game_reminder(self.step, self.expected), False)
        self.assertEqual(json.loads(s.timers.path.read_bytes()), [self.expected])
        s = self.session()
        s.timers.list = [self.expected]
        self.assertIs(s.save_game_reminder(self.step, self.expected), False)

    def test_a_changed_or_expired_appointment_is_not_replaced(self):
        s = self.session()
        self.assertIs(s.save_game_reminder(dict(self.step, at="12:30"), self.expected), False)
        self.now = self.expected["at"]
        self.assertIs(s.save_game_reminder(self.step, self.expected), False)
        self.assertEqual(s.timers.list, [])
        self.assertFalse(s.timers.path.exists())


class WatchDeadlines(unittest.TestCase):
    """Other work gets priority, without starting the watch interval over."""
    def setUp(self):
        self.now, self.reads = 0., []
        self.enterContext(patch.object(horizon, "time", Fake(time=lambda: 1000 + self.now, monotonic=lambda: self.now)))
        self.part = Fake(known=[], fresh=0., look=self.look)
        self.s = Fake(host=Fake(addons={"agents": self.part}), terppilot=Fake(steps=[], written=[]),
                      epoch=1, pending=None, head=None, dictation=Fake(on=False), push=lambda **kw: None)

    def look(self, wait):
        self.reads.append(self.now)
        row = dict(id="one", state="needs_you" if self.now >= 4 else "working", updated=4)
        return [dict(app="codex", ok=True, rows=[row])]

    def start(self, goal=SESSIONS):
        self.s.standing = w = horizon.Watch(1, goal, "sessions", self.s)
        return w

    def test_short_jobs_cannot_keep_postponing_the_next_check(self):
        for goal in (SESSIONS, "Watch my sessions until I say stop"):
            with self.subTest(goal=goal):
                self.now, self.reads = 0., []
                w = self.start(goal)
                arrivals = [5., 10., 15.]
                def get(timeout):
                    if arrivals and arrivals[0] <= self.now + timeout:
                        self.now = arrivals.pop(0)
                        return "another job"
                    self.now += timeout
                    raise queue.Empty
                self.s.jobs = Fake(get=get, empty=lambda: True)
                self.assertEqual(w.next_job(self.s), "another job")
                self.assertEqual(w.next_job(self.s), "another job")  # wins the tie at 10
                self.assertEqual(w.next_job(self.s), (1, goal, [], w))
                self.assertEqual(self.reads, [0., 10.])
                self.assertEqual(arrivals, [15.])

    def test_job_during_a_read_leaves_the_check_due(self):
        w = self.start()
        def get(timeout):
            if len(self.reads) == 2:
                self.assertEqual(timeout, 0)
                return "just arrived"
            self.now += timeout
            raise queue.Empty
        self.s.jobs = Fake(get=get, empty=lambda: False)
        self.assertEqual(w.next_job(self.s), "just arrived")
        self.assertEqual(w.last["codex"], {("one", "working", None)})
        self.s.jobs = Fake(get=self.idle, empty=lambda: True)
        self.assertEqual(w.next_job(self.s), (1, SESSIONS, [], w))
        self.assertEqual(self.reads, [0., 10., 10.])

    def idle(self, timeout):
        self.now += timeout
        raise queue.Empty

    def test_dictation_delays_an_overdue_check_without_spinning(self):
        w = self.start()
        self.now, self.s.dictation.on = 14., True
        def get(timeout):
            self.assertGreater(timeout, 0)
            self.assertLessEqual(timeout, 1)
            self.s.dictation.on = False
            self.idle(timeout)
        self.s.jobs = Fake(get=get, empty=lambda: True)
        self.assertEqual(w.next_job(self.s), (1, SESSIONS, [], w))
        self.assertLessEqual(self.now, 15.)
        self.assertEqual(self.reads, [0., self.now])

    def test_reconnect_backoff_survives_a_short_job(self):
        w = self.start()
        def unavailable(wait):
            self.part.look = self.look
            raise TimeoutError()
        self.part.look = unavailable
        def get(timeout):
            if self.now == 10:
                self.now += 6
                return "another job"
            self.idle(timeout)
        self.s.jobs = Fake(get=get, empty=lambda: True)
        self.assertEqual(w.next_job(self.s), "another job")
        self.assertEqual(w.delay, 20)
        self.assertEqual(w.next_job(self.s), (1, SESSIONS, [], w))
        self.assertEqual(self.reads, [0., 30.])
        self.assertEqual(w.delay, 10)


class SlowSessions(unittest.TestCase):
    """Real Hub and watch, with local adapters and controlled replies."""
    def setUp(self):
        import agents_test as fixture
        self.gate = threading.Event()
        self.gate.set()
        self.agent = fixture.App("codex", [])
        self.calls, self.version = 0, 1
        self.state, self.wait = "needs_you", .15

        def reply(limit):
            self.calls += 1
            version, state = self.version, self.state
            if not self.gate.wait(4):
                raise AssertionError("test did not release the reply")
            return [dict(app="codex", id="shared", state=state, updated=version,
                         title=f"Request {version}", status="idle", extra="")]

        self.agent.list = reply
        self.hub = fixture.Hub(dict(codex=self.agent, claude=fixture.App("claude", [])))
        host = fixture.Host()
        with patch.object(fixture.agents.parts, "stays", return_value=True):
            part = self.part = fixture.Agents(host, self.hub)
        self.addCleanup(part.close)
        self.addCleanup(self.gate.set)
        host.addons = {"agents": part}
        self.s = Fake(host=host, terppilot=Fake(steps=[], written=str))
        part.look()
        self.w = horizon.Watch(1, SESSIONS, "sessions", self.s)
        self.version, part.fresh = 2, 0
        self.gate.clear()
        look = part.look
        part.look = lambda **kw: look(**dict(kw, wait=self.wait))

    def release(self):
        self.gate.set()
        self.hub._asking["codex"].result(2)

    def test_late_change_is_seen_once_without_reporting_stale_requests(self):
        self.assertEqual(self.w.seen(self.s), self.w.last)
        self.assertEqual(set(self.w.pending_reads), {"codex"})
        self.assertEqual(self.w.live, {"claude"})
        for text in (self.part.status(), self.part.waiting(), self.part.which({"state": "working"})):
            self.assertIn("could not reach Codex", text)
            self.assertNotIn("Request 1", text)
        self.assertNotIn("waiting for you", self.w.line)
        self.assertIn("reconnect", self.w.line)
        self.assertTrue(all(not a["rows"] for a in self.part.known if not a["ok"]))
        self.release()
        self.gate.clear()
        self.part.fresh = 0
        following = horizon.Watch(1, SESSIONS, "sessions", self.s, previous=self.w)
        self.assertEqual(following.seen(self.s)["codex"], {("shared", "needs_you", 2)})
        self.assertEqual(self.calls, 2)
        self.assertFalse(following.pending_reads)
        self.assertFalse(self.agent.sent)
        self.version = 3
        self.gate.set()
        self.assertEqual(following.seen(self.s)["codex"], {("shared", "needs_you", 3)})

    def test_a_new_lookup_cannot_consume_an_old_watch_result(self):
        self.w.seen(self.s)
        self.release()
        self.version = 3
        self.assertIn("Request 3", self.part.waiting())
        self.gate.clear()
        self.assertEqual(self.w.seen(self.s)["codex"], {("shared", "needs_you", 3)})
        self.assertFalse(self.w.pending_reads)
        self.assertEqual(self.calls, 3)
        self.assertFalse(self.agent.sent)

    def test_a_late_private_reply_stays_private(self):
        self.w.seen(self.s)
        self.release()
        self.part.private = lambda name, title="": name == "codex"
        with self.assertRaises(LookupError):
            self.w.seen(self.s)
        self.assertNotIn("codex", self.w.pending_reads)
        self.assertEqual(self.calls, 2)

    def test_hidden_app_loses_its_ticket_even_if_only_the_panel_notices(self):
        self.w.seen(self.s)
        self.assertIn("codex", self.w.pending_reads)
        with patch.object(self.part, "private", side_effect=lambda name, title="": name == "codex"):
            self.assertFalse(self.part.look(only=["codex"])[0]["ok"])
            self.release()
        self.version, self.state = 3, "working"
        got = self.w.seen(self.s)
        self.assertEqual(got["codex"], {("shared", "working", None)})
        self.assertFalse(self.w.notice(got))
        self.assertEqual(self.calls, 3)
        self.assertFalse(self.agent.sent)

    def test_visibility_changes_between_polls_require_a_fresh_read(self):
        import agents
        rules = Fake(all=lambda: [], stamp=1)
        rules.hides = lambda app, title="": app == "Codex" and rules.stamp == 2
        self.part.fresh = time.time()
        self.w = horizon.Watch(1, "Watch my sessions until I say stop", "sessions", self.s)
        self.part.fresh = 0
        with patch.object(agents.privacy, "names", rules):
            self.w.seen(self.s)
            self.assertIn("codex", self.w.pending_reads)
            rules.stamp = 2
            self.assertTrue(self.part.private("codex"))
            self.release()                      # the reply arrived during the hidden interval
            rules.stamp = 3
            row = dict(app="codex", id="other", title="Request 2", state="done", updated=3, status="idle")
            with patch.object(self.agent, "list", return_value=[row]) as fresh:
                got = self.w.seen(self.s)
                fresh.assert_called_once()
            self.assertEqual(got["codex"], {("other", "done", None)})
            self.assertFalse(self.w.notice(got))   # same title as the late reply, different session
            self.assertFalse(self.w.pending_reads)
            self.assertFalse(self.agent.sent)

    def test_newly_private_titles_and_projects_are_filtered_from_a_recent_list(self):
        self.gate.set()
        cached = self.part.look()
        row = next(a for a in cached if a["app"] == "codex")["rows"][0]
        row["place"] = "Project"
        self.assertTrue(self.w.notice(self.w.seen(self.s)))
        for name in (row["title"], row["place"]):
            with patch.object(self.part, "private", side_effect=lambda app, title="": title == name):
                got = self.w.seen(self.s)
                self.assertFalse(got["codex"])
                self.assertFalse(self.w.notice(got))
        self.assertEqual(self.calls, 2)

    def test_private_list_change_invalidates_both_recent_and_inflight_lists(self):
        self.gate.set()
        self.part.look()
        self.state = "working"
        with patch.object(self.part, "session_rules", return_value="changed"):
            self.assertEqual(self.w.seen(self.s)["codex"], {("shared", "working", None)})
        self.assertEqual(self.calls, 3)
        with patch.object(self.part, "session_rules", side_effect=["before", "after"]):
            got = self.part.look(only=["codex"])[0]
        self.assertFalse(got["ok"])
        self.assertFalse(got["rows"])

    def test_fresh_request_arriving_during_a_poll_waits_for_its_own_reply(self):
        self.w.seen(self.s)
        self.version = 3
        started = threading.Event()
        active = self.hub._request

        def noticed(name, limit, pending):
            request = active(name, limit, pending)
            started.set()
            return request

        with patch.object(self.hub, "_request", side_effect=noticed):
            new = self.part.pool.submit(self.hub.list, only=["codex"], wait=3)
            self.assertTrue(started.wait(1))
            self.gate.set()
            fresh = new.result(3)[0]
        self.assertTrue(fresh["ok"])
        self.assertEqual(fresh["rows"][0]["updated"], 3)
        self.assertEqual(self.calls, 3)
        self.assertFalse(self.agent.sent)

    def test_stop_before_a_late_reply_can_be_delivered(self):
        s = self.s
        s.epoch, s.standing, s.pending, s.dictation = 1, self.w, None, Fake(on=False)
        s.jobs, pushed = queue.Queue(), []
        s.push = lambda **d: pushed.append(d)
        self.w.seen(s)
        self.release()

        def stop_first(timeout):
            if s.epoch == 1:
                s.epoch += 1
                s.standing = None
                raise queue.Empty
            return "stop"

        s.jobs.get = lambda timeout=None: stop_first(timeout)
        self.assertEqual(self.w.next_job(s), "stop")
        self.assertFalse(pushed)
        self.assertFalse(self.agent.sent)

    def test_an_unsuccessful_interactive_read_cannot_erase_a_late_change(self):
        self.w.seen(self.s)
        self.release()
        self.gate.clear()
        self.version = 3
        self.assertIn("could not reach Codex", self.part.waiting())
        self.assertEqual(self.w.seen(self.s)["codex"], {("shared", "needs_you", 2)})
        self.assertFalse(self.w.pending_reads)
        self.assertEqual(self.calls, 3)
        self.assertFalse(self.agent.sent)

    def test_single_app_refresh_supersedes_a_late_change(self):
        self.w.seen(self.s)
        self.release()
        self.version = 3
        self.assertIn("Request 3", self.part.waiting("codex"))
        self.gate.clear()
        self.assertEqual(self.w.seen(self.s)["codex"], {("shared", "needs_you", 3)})
        self.assertEqual(self.calls, 3)

    def test_refresh_resolves_a_request_while_the_watch_waits_for_another_app(self):
        self.w.seen(self.s)
        self.release()
        self.version, self.state, self.wait = 3, "working", 3
        started, resume = threading.Event(), threading.Event()

        def slow(limit):
            started.set()
            if not resume.wait(4):
                raise AssertionError("test did not release the second app")
            return []

        with patch.object(self.hub["claude"], "list", side_effect=slow):
            poll = self.part.pool.submit(self.w.seen, self.s)
            try:
                self.assertTrue(started.wait(1))
                fresh = self.part.look(only=["codex"])[0]
                self.assertEqual(fresh["rows"][0]["state"], "working")
            finally:
                resume.set()
            got = poll.result(3)
        self.assertEqual(got["codex"], {("shared", "working", None)})
        self.assertFalse(self.w.notice(got))
        self.assertFalse(self.w.pending_reads)
        self.assertEqual(self.calls, 3)
        self.assertFalse(self.agent.sent)

    def test_a_refresh_can_resolve_the_request_after_its_caller_timed_out(self):
        self.w.seen(self.s)
        self.release()
        self.gate.clear()
        self.version, self.state = 3, "working"
        self.assertFalse(self.part.look(only=["codex"])[0]["ok"])
        self.release()
        got = self.w.seen(self.s)
        self.assertEqual(got["codex"], {("shared", "working", None)})
        self.assertFalse(self.w.notice(got))
        self.assertFalse(self.w.pending_reads)
        self.assertEqual(self.calls, 3)
        self.assertFalse(self.agent.sent)

    def test_a_failed_lookup_after_a_late_refresh_keeps_the_latest_success(self):
        self.w.seen(self.s)
        self.release()
        self.gate.clear()
        self.version = 3
        self.assertFalse(self.part.look(only=["codex"])[0]["ok"])
        self.release()
        with patch.object(self.agent, "list", side_effect=TimeoutError):
            self.assertFalse(self.part.look(only=["codex"])[0]["ok"])
        self.assertEqual(self.w.seen(self.s)["codex"], {("shared", "needs_you", 3)})
        self.assertFalse(self.w.pending_reads)

    def test_a_late_loss_of_access_supersedes_an_unread_alert(self):
        from agent_connect.core import ConnectError
        self.w.seen(self.s)
        self.release()
        self.gate.clear()

        def denied(limit):
            if not self.gate.wait(4):
                raise AssertionError("test did not release the refusal")
            raise ConnectError("codex: permission denied")

        with patch.object(self.agent, "list", side_effect=denied):
            self.assertIn("in time", self.part.look(only=["codex"])[0]["why"])
            with self.assertRaises(ConnectError):
                self.release()
        with self.assertRaisesRegex(LookupError, "needs attention"):
            self.w.seen(self.s)
        self.assertFalse(self.w.pending_reads)
        self.assertFalse(self.agent.sent)

    def test_timeout_from_the_adapter_is_a_finished_request(self):
        self.gate.set()
        with patch.object(self.agent, "list", side_effect=TimeoutError):
            self.assertEqual(self.w.seen(self.s), self.w.last)
        self.assertFalse(self.w.pending_reads)
        self.assertEqual(self.w.seen(self.s)["codex"], {("shared", "needs_you", 2)})

    def test_watch_survives_its_first_slow_read(self):
        self.part.private = lambda name, title="": name == "claude"
        watch = horizon.Watch(2, SESSIONS, "sessions", self.s)
        self.assertIn("Reconnecting", watch.line)
        self.release()
        self.assertEqual(watch.seen(self.s), {"codex": {("shared", "needs_you", 2)}})

    def busy_start(self):
        self.part.private = lambda name, title="": name == "claude"
        self.wait = .03
        started, reply = threading.Event(), self.agent.list
        def panel(limit):
            started.set()
            return reply(limit)
        with patch.object(self.agent, "list", panel):
            # The interactive read owns the adapter throughout watch startup.
            refresh = self.part.pool.submit(type(self.part).look, self.part, wait=3)
            self.assertTrue(started.wait(1))
            s = self.s
            s.epoch, s.pending, s.dictation = 2, None, Fake(on=False)
            s.push = lambda **kw: None
            watch = s.standing = horizon.Watch(2, SESSIONS, "sessions", s)
        self.assertIn("Reconnecting", watch.line)
        self.assertFalse(watch.last or watch.live)
        self.assertEqual(self.calls, 2)  # setup and panel, no abandoned watch read
        return watch, refresh

    def test_busy_start_waits_for_its_own_fresh_poll(self):
        from unittest.mock import Mock
        watch, refresh = self.busy_start()
        for delay in (40, 60, 60):
            self.s.jobs = Fake(get=Mock(side_effect=[queue.Empty, None]), empty=lambda: True)
            self.assertIsNone(watch.next_job(self.s))
            self.assertEqual(watch.delay, delay)
            self.assertEqual(self.calls, 2)
        self.release()
        self.assertEqual(refresh.result(1)[0]["rows"][0]["updated"], 2)
        self.version = 3
        self.s.jobs = Fake(get=Mock(side_effect=[queue.Empty, None]), empty=lambda: True)
        self.assertEqual(watch.next_job(self.s), (2, SESSIONS, [], watch))
        self.assertEqual(watch.last, {"codex": {("shared", "needs_you", 3)}})
        self.assertEqual(watch.delay, 10)
        self.assertEqual(self.calls, 3)
        self.assertFalse(watch.pending_reads or self.agent.sent)

    def test_busy_start_respects_stop_before_the_retry(self):
        watch, refresh = self.busy_start()
        self.release()
        refresh.result(1)
        self.s.epoch, self.s.standing = 3, None
        self.s.jobs = Fake(get=lambda: "next order")
        self.assertEqual(watch.next_job(self.s), "next order")
        self.assertEqual(self.calls, 2)
        self.assertFalse(self.agent.sent)

    def test_busy_start_drops_a_newly_private_app(self):
        watch, refresh = self.busy_start()
        self.release()
        refresh.result(1)
        self.part.private = lambda *args: True
        with self.assertRaises(LookupError):
            watch.seen(self.s)
        self.assertEqual(self.calls, 2)
        self.assertFalse(watch.pending_reads or self.agent.sent)

    def test_closed_or_denied_is_not_a_busy_start(self):
        from agent_connect.core import ConnectError, NotOpen
        self.part.private = lambda name, title="": name == "claude"
        for error in (NotOpen("codex: it is not open"), ConnectError("codex: permission denied")):
            with self.subTest(error=error), patch.object(self.agent, "list", side_effect=error):
                with self.assertRaises(LookupError):
                    horizon.Watch(2, SESSIONS, "sessions", self.s)
        self.assertFalse(self.agent.sent)


class ProviderWatches(unittest.TestCase):
    def setUp(self):
        import agents
        from agent_connect.adapters.omp import OmpAdapter
        from agent_connect.hub import Hub

        self.now = 1000.
        self.enterContext(patch.object(horizon, "time", Fake(monotonic=lambda: self.now, time=lambda: self.now)))
        link = "a" * 32
        def live(n, folder, title):
            card = dict(id=f"00000000-0000-0000-0000-{n:012d}", title=title, cwd=folder, state="working",
                        pid=n, began=1000, changed=2000, connection=link, target=str(n) * 32)
            return OmpAdapter._live(card, 2)

        self.target = live(1, r"C:\work\Atlas", "Compiler")
        self.other = live(2, r"C:\work\Billing", "Atlas")
        self.rows = [self.target, self.other]
        self.unrelated = dict(app="claude", id="invoice", title="Unrelated invoice", state="needs_you",
                              status="active", updated=3, extra=r"C:\work\Atlas")
        def adapter(rows):
            return Fake(list=Mock(side_effect=lambda limit: [dict(r) for r in rows]), read=Mock(return_value=[]),
                        send=Mock(), close=lambda: None)
        self.omp, self.claude = adapter(self.rows), adapter([self.unrelated])
        self.omp.connection = lambda: link
        self.p, self.desktop = planner(Stage(), lambda _: "look wait\n")
        host = self.p.host = Fake(addons={}, push=Mock(), owner=lambda do: self.part if do == "agent" else None)
        with patch.object(agents.parts, "stays", return_value=True):
            self.part = agents.Agents(host, Hub(dict(omp=self.omp, claude=self.claude)))
        self.addCleanup(self.part.close)
        self.part.private = lambda *args: False
        self.part.session_rules = lambda: ()
        host.addons["agents"] = self.part
        self.s = Fake(host=host, epoch=1, terppilot=self.p, pending=False, dictation=Fake(on=False), push=host.push)

    def poll(self):
        self.now += 10
        self.s.jobs = Fake(get=Mock(side_effect=[queue.Empty, None]), empty=lambda: True)
        return self.s.standing.next_job(self.s)

    def test_omp_watch_ignores_cached_claude_and_alerts_locally(self):
        self.part.look()  # A recent all-app panel already has a Claude question.
        self.part.fresh = self.now
        self.claude.list.reset_mock()
        goal = "Watch my OMP sessions until I say stop"
        result = self.p.run(goal, None, pilot.LOCAL_TURNS, self.desktop)
        self.assertEqual((result["status"], result["calls"]), ("waiting", 0))
        self.s.standing = watch = horizon.Watch(1, goal, horizon.watching(goal), self.s)
        self.assertNotIn("waiting for you", watch.line)
        self.unrelated.update(updated=4)
        self.assertIsNone(self.poll())
        self.target.update(state="needs_you", status="waiting", updated=5)
        self.assertEqual(self.poll(), (1, goal, [], watch))
        result = self.p.run(goal, None, pilot.LOCAL_TURNS, self.desktop, returning=watch)
        self.assertEqual((result["status"], result["calls"]), ("waiting", 0))
        self.assertIn("needs you", result["say"])
        self.s.standing = horizon.Watch(1, goal, "sessions", self.s, watch)
        self.assertIsNone(self.poll())
        self.assertFalse(self.p.brain.prompts)
        self.claude.list.assert_not_called()
        for adapter in (self.omp, self.claude):
            adapter.read.assert_not_called()
            adapter.send.assert_not_called()

    def test_omp_project_watch_alerts_only_for_the_live_folder(self):
        for name in ("Atlas", "Claude"):
            with self.subTest(project=name):
                goal = f"Watch my OMP threads for project {name} until I say stop"
                self.target.update(extra="C:\\work\\" + name, place=name, state="working", status="working")
                self.other.update(title=name, state="working", status="working")
                self.s.standing = watch = horizon.Watch(1, goal, horizon.watching(goal), self.s)
                self.other.update(state="needs_you", status="waiting", updated=4)
                self.assertIsNone(self.poll())
                self.target.update(state="needs_you", status="waiting", updated=5)
                self.assertEqual(self.poll(), (1, goal, [], watch))
                self.assertIn("needs you", watch.announcement)
                self.claude.list.assert_not_called()
                self.omp.read.assert_not_called()
                self.omp.send.assert_not_called()

    def test_omp_project_watch_rejects_unverified_or_ambiguous_roots(self):
        goal = "Watch my OMP threads for project Atlas until I say stop"
        for reason, changes in (("disconnected", dict(status="not connected", _binding=None, _pid=0)),
                                ("relative", dict(extra="Atlas")), ("two folders", {})):
            with self.subTest(reason=reason):
                self.omp.list.reset_mock()
                self.rows[:] = [dict(self.target, **changes)]
                if reason == "two folders":
                    self.rows.append(dict(self.other, extra=r"D:\folder\other\Atlas", place="Atlas"))
                with self.assertRaises(LookupError):
                    horizon.Watch(1, goal, horizon.watching(goal), self.s)
                self.omp.list.assert_called()
                self.claude.list.assert_not_called()
                self.omp.read.assert_not_called()
                self.omp.send.assert_not_called()

    def test_provider_only_names_and_screen_requests(self):
        for name, key in (("Claude Code", "claude"), ("Codex", "codex"), ("OMP", "omp"), ("Tern", "tern"),
                          ("Antigravity", "agy"), ("T3 Code", "t3"), ("Tee three code", "t3"),
                          ("Hermes", "hermes"), ("Hermes Agent", "hermes"), ("Grok Bot", "grok")):
            for order in (f"Watch {name}", f"Watch my sessions in {name}", f"Monitor my active {name} sessions",
                          f"Keep an eye on all of my {name} threads", f"Handle {name} sessions"):
                with self.subTest(order=order):
                    goal = order + " while I'm gone"
                    self.assertEqual(horizon.watching(goal), "sessions")
                    scope = horizon.session_scope(goal)
                    self.assertEqual((scope.app, scope.manage), (key, order.startswith("Handle")))
                    self.assertEqual(bool(horizon.remit("sessions", goal, dict(do="agent", act="send"))), not scope.manage)
                    self.assertTrue(horizon.remit("sessions", goal, dict(do="agent", act="ask")))
            for surface in ("window", "tab", "screen"):
                order = f"Watch the {name} {surface} until I say stop"
                self.assertEqual(horizon.watching(order), "window", order)
        self.assertEqual(horizon.watching("Watch my T3 Chat window until I say stop"), "window")
        project = horizon.session_scope("Watch my Codex sessions in OMP until I say stop")
        self.assertEqual((project.app, project.name), ("codex", "OMP"))
        self.assertIsNone(horizon.session_scope("Watch my sessions until I say stop"))
        for mixed in ("OMP and Tern", "OMP or Codex", "OMP except Billing"):
            scope = horizon.session_scope(f"Manage {mixed} until I say stop")
            self.assertFalse(scope.name or scope.manage, mixed)

    def test_unrelated_poll_and_pending_question_cannot_follow_into_an_omp_watch(self):
        goal = "Watch OMP until I say stop"
        cached = {"claude": frozenset({("old", "needs_you", 6)})}
        self.p.first_sessions = self.p.session_report = self.part, cached
        self.p.session_incomplete = {"claude"}
        self.p.session_portions = {"claude": (cached["claude"], {"old"})}
        self.s.standing = watch = horizon.Watch(1, goal, horizon.watching(goal), self.s)
        self.assertEqual(set(watch.last), {"omp"})
        self.assertNotIn("waiting for you", watch.line)
        self.assertIn("OMP", watch.line)
        self.assertFalse(watch.incomplete or watch.portions)
        self.assertIsNone(self.poll())
        self.claude.list.assert_not_called()

    def test_an_absent_or_hidden_provider_does_not_mean_all_apps(self):
        for goal in ("Watch Tern until I say stop", "Watch OMP sessions until I say stop"):
            with self.subTest(goal=goal):
                self.part.private = lambda app, *args: app == "omp"
                with self.assertRaises(LookupError):
                    horizon.Watch(1, goal, "sessions", self.s)
        self.claude.list.assert_not_called()
        self.omp.list.assert_not_called()

    def test_temporary_loss_does_not_replace_an_omp_watch_with_claude(self):
        goal = "Monitor my active OMP sessions while I'm gone"
        self.s.standing = watch = horizon.Watch(1, goal, "sessions", self.s)
        self.omp.list.side_effect = ConnectionError("offline")
        with self.assertRaises(ConnectionError):
            watch.seen(self.s)
        self.omp.list.side_effect = lambda limit: [dict(r) for r in self.rows]
        self.target.update(state="needs_you", status="waiting", updated=9)
        self.assertEqual(self.poll(), (1, goal, [], watch))
        self.claude.list.assert_not_called()

    def test_no_message_to_a_terminal_question_during_management(self):
        from pc import Trouble
        self.target.update(state="needs_you", status="waiting", updated=5)
        self.p.session_scope = scope = horizon.session_scope("Manage my OMP sessions while I am gone")
        self.p.host.terppilot = self.p
        self.part.allow = Mock()
        report = self.part.serve(horizon.SessionRead(dict(do="agent", act="status"), scope=scope))
        self.assertIn("Compiler in OMP", report)
        self.assertNotIn("invoice", report)
        with self.assertRaises(Trouble):
            self.part.serve(horizon.SessionRead(dict(do="agent", act="send", to="Compiler in OMP", text="Go ahead"), scope=scope))
        self.part.allow.assert_not_called()
        self.omp.send.assert_not_called()
        self.claude.list.assert_not_called()

    def test_tern_watch_can_only_observe_a_bound_live_pane(self):
        from agent_connect.adapters.tern import TernAdapter
        terminal = TernAdapter()
        row = terminal._conv("100-20", dict(pane=1, pid=11, title="Build", command="codex",
                                              state="working", cwd=r"C:\work\Atlas"), "a" * 32)
        tern = Fake(list=Mock(side_effect=lambda limit: [dict(row)]), read=Mock(), send=Mock(), close=lambda: None)
        with patch.dict(self.part.hub.apps, tern=tern):
            for phrase in ("Watch Tern", "Monitor Tern sessions for project Atlas"):
                goal = phrase + " while I am gone"
                row.update(state="working", status="working")
                self.s.standing = watch = horizon.Watch(1, goal, "sessions", self.s)
                row.update(state="needs_you", status="waiting_input", updated=8)
                self.assertEqual(self.poll(), (1, goal, [], watch))
                self.assertIn("needs you", watch.announcement)
            row["_binding"] = None
            with self.assertRaises(LookupError):
                horizon.Watch(1, goal, "sessions", self.s)
        self.omp.list.assert_not_called()
        self.claude.list.assert_not_called()
        tern.read.assert_not_called()
        tern.send.assert_not_called()

    def test_omp_project_watch_needs_an_explicit_duration(self):
        request = "Watch my OMP threads for project Atlas"
        self.assertFalse(horizon.watching(request))
        self.assertEqual(horizon.watching(request + " until I say stop"), "sessions")


class SessionCoverage(unittest.TestCase):
    """A short panel snapshot cannot answer a question about every session."""
    def setUp(self):
        import agents
        from agent_connect.core import ConnectError, ThreadList
        from agent_connect.hub import Hub

        self.rows, self.limits, self.failed = [], [], False
        def listing(limit):
            self.limits.append(limit)
            if self.failed and limit > 80:
                raise ConnectError("t3: temporary read failure")
            return ThreadList([dict(r) for r in self.rows], limit)

        self.adapter = Fake(list=listing, read=Mock(return_value=[]), send=Mock(), close=lambda: None)
        host = Fake(addons={}, push=Mock(), approve=Mock(return_value=False), said=SESSIONS)
        with patch.object(agents.parts, "stays", return_value=True):
            self.part = agents.Agents(host, Hub(dict(t3=self.adapter)))
        self.addCleanup(self.part.close)
        self.part.private = lambda *args: False
        self.part.session_rules = lambda: ()
        host.addons["agents"] = self.part
        self.s = Fake(host=host, epoch=1, terppilot=Fake(steps=[], written=[]), pending=False,
                      dictation=Fake(on=False), push=host.push)

    def start(self, count):
        rows = [dict(app="t3", id=str(i), title=f"Job {i}", state="idle", status="completed",
                     updated=1700000000 - i, extra="") for i in range(1, count + 1)]
        self.rows = rows[:81]  # the first observation can be complete even if the next exceeds the limit
        self.s.standing = horizon.Watch(1, SESSIONS, "sessions", self.s)
        self.rows = rows
        self.rows[-1].update(state="needs_you", _request=(17,))  # no timestamp or order change
        panel = self.part.look()[0]
        self.assertTrue(panel.get("partial"))
        self.assertEqual(len(panel["rows"]), 80)
        self.assertFalse(any(r["state"] == "needs_you" for r in panel["rows"]))
        self.limits.clear()

    def poll(self):
        self.s.jobs = Fake(get=Mock(side_effect=[queue.Empty, None]), empty=lambda: True)
        return self.s.standing.next_job(self.s)

    def test_a_fresh_partial_panel_cannot_hide_an_approval_on_thread_81(self):
        self.start(81)
        watch = self.s.standing
        self.assertEqual(self.poll(), (1, SESSIONS, [], watch))
        self.assertTrue(any(limit > 80 for limit in self.limits))
        self.assertEqual(watch.due, {"t3"})
        self.assertIn(("81", "needs_you", (17,)), watch.last["t3"])
        self.adapter.read.assert_not_called()
        for act in ("waiting", "status"):
            read = horizon.SessionRead(do="agent", act=act)
            self.assertIn("Job 81", self.part.serve(read))
            self.assertFalse(read.incomplete)
            self.assertEqual(read.seen["t3"], watch.last["t3"])
        self.assertIsNone(self.poll())  # no second wake for that request
        self.adapter.send.assert_not_called()
        self.s.host.approve.assert_not_called()

    def incomplete(self, count, failed):
        self.start(count)
        self.failed = failed
        self.poll()
        self.assertTrue(any(limit > 80 for limit in self.limits))
        self.assertFalse(self.s.standing.due)
        for act in ("waiting", "status"):
            read = horizon.SessionRead(do="agent", act=act)
            answer = self.part.serve(read)
            self.assertIn("t3", read.incomplete)
            self.assertTrue(answer)
            self.assertNotIn("none of your agents", answer.lower())
        self.adapter.read.assert_not_called()
        self.adapter.send.assert_not_called()
        self.s.host.approve.assert_not_called()

    def test_a_deeper_read_after_a_partial_one_does_not_replay_the_same_request(self):
        self.start(81)
        self.assertIsNotNone(self.poll())
        watch = self.s.standing
        watch.due.clear()
        before = watch.last
        self.rows.extend(dict(self.rows[0], id=str(i)) for i in range(82, 502))
        self.assertIsNone(self.poll())
        self.assertEqual(watch.last, before)
        self.assertIn("t3", watch.incomplete)
        self.assertIn("some sessions", watch.line)
        self.rows = self.rows[:81]
        self.assertIsNone(self.poll())
        self.assertFalse(watch.incomplete)
        self.rows[-1]["_request"] = (18,)
        self.assertIsNotNone(self.poll())
        self.assertEqual(watch.due, {"t3"})
        self.adapter.send.assert_not_called()
        self.s.host.approve.assert_not_called()

    def test_partial_rows_prove_visible_questions_once_without_dispatch(self):
        for goal in (SESSIONS, "Watch my sessions until I say stop"):
            with self.subTest(goal=goal):
                self.start(501)
                self.rows[-1].update(state="idle")  # row 501 becoming visible is not a second blocker
                watch = self.s.standing = horizon.Watch(1, goal, "sessions", self.s)
                self.assertIn("t3", watch.incomplete)
                self.assertIsNone(self.poll())
                self.rows[0].update(state="needs_you", _request=(1, 2))
                self.assertEqual(self.poll(), (1, goal, [], watch))
                self.assertIn("One session needs you", watch.announcement)
                self.assertIn("only check some", watch.announcement)
                self.assertEqual(watch.incomplete, {"t3"})
                if goal == SESSIONS:
                    self.assertEqual(watch.due, {"t3"})
                    self.assertTrue(watch.partial_notice)
                self.rows[0]["_request"] = (2,)
                self.assertIsNone(self.poll())
                # Disappear below the limit, then return in a complete read.
                self.rows.append(self.rows.pop(0))
                self.assertIsNone(self.poll())
                self.rows = self.rows[-1:] + self.rows[:499]
                self.assertIsNone(self.poll())
                self.assertFalse(watch.incomplete)
                self.rows[0]["_request"] = (3,)
                self.assertIsNotNone(self.poll())
                self.adapter.send.assert_not_called()
                self.s.host.approve.assert_not_called()

    def test_only_partial_then_offline_reconnects(self):
        self.start(501)
        watch = self.s.standing = horizon.Watch(1, SESSIONS, "sessions", self.s)
        self.failed = True
        self.assertIsNone(self.poll())
        self.assertFalse(watch.error)
        self.assertEqual(watch.delay, 20)
        self.assertIn("t3", watch.incomplete)
        self.failed = False
        self.rows[0].update(state="needs_you", _request=(4,))
        self.assertIsNotNone(self.poll())
        self.assertEqual(watch.due, {"t3"})
        self.adapter.send.assert_not_called()

    def after_local_notice(self):
        before = self.s.standing
        self.assertTrue(before.partial_notice)
        self.assertIn("One session needs you", before.announcement)
        self.s.terppilot.session_portions = before.portions
        self.s.terppilot.session_incomplete = before.incomplete
        self.s.standing = horizon.Watch(1, SESSIONS, "sessions", self.s, before)
        return self.s.standing

    def test_a_shorter_complete_list_cannot_replay_a_visible_question(self):
        self.start(501)
        self.rows[-1]["state"] = "idle"
        self.s.standing = horizon.Watch(1, SESSIONS, "sessions", self.s)
        self.rows[0].update(state="needs_you", _request=(1,))
        self.assertIsNotNone(self.poll())
        watch = self.after_local_notice()
        extra, self.rows = self.rows[499:], self.rows[:499]
        self.assertIsNone(self.poll())
        self.assertFalse(watch.due or watch.incomplete)
        self.failed = True
        self.assertIsNone(self.poll())
        self.failed = False
        self.rows.extend(extra)
        self.assertIsNone(self.poll())
        self.rows[0]["_request"] = (2,)
        self.assertIsNotNone(self.poll())
        self.after_local_notice()
        self.assertIsNone(self.poll())
        self.adapter.send.assert_not_called()

    def test_a_partial_question_during_an_outage_is_announced_before_recovery(self):
        for keep, back in ((False, False), (True, False), (False, True)):
            with self.subTest(keep=keep, back=back):
                self.s.terppilot = Fake(steps=[], written=[])
                self.start(501)
                extra = self.rows.pop()
                self.rows[0].update(state="needs_you", _request=(1,))
                self.assertIsNotNone(self.poll())
                watch = self.s.standing
                self.assertTrue(watch.defer(Fake(host="test.invalid", port=443)))
                watch.reachable = lambda: False
                self.failed = True
                self.assertIsNone(self.poll())
                self.failed = False
                self.rows.append(extra)
                self.assertIsNone(self.poll())
                self.rows[0]["_request"] = (1, 2) if keep else (2,)
                watch.reachable = lambda: back
                self.assertIsNotNone(self.poll())
                after = self.after_local_notice()
                # An old question disappearing cancels its retry. It does
                # not mean that a connection probe succeeded.
                self.assertEqual(after.alerts, {("t3", ("1", 1))} if keep else set())
                if back:
                    self.assertEqual(bool(after.outage), keep)
                else:
                    self.assertEqual(after.outage, ("test.invalid", 443))
                    self.assertEqual((after.interval, after.probe_at), (watch.interval, watch.probe_at))
                after.reachable = lambda: False
                self.assertIsNone(self.poll())
                self.rows.pop()
                self.assertIsNone(self.poll())
                after.reachable = lambda: True
                self.assertEqual(bool(self.poll()), keep)
                self.assertFalse(after.partial_notice)
                self.assertIsNone(self.poll())
                self.adapter.send.assert_not_called()
                self.s.host.approve.assert_not_called()

    def test_stop_during_a_partial_outage_probe_discards_the_notice(self):
        self.start(501)
        extra = self.rows.pop()
        self.rows[0].update(state="needs_you", _request=(1,))
        self.assertIsNotNone(self.poll())
        watch = self.s.standing
        self.assertTrue(watch.defer(Fake(host="test.invalid", port=443)))
        self.rows.append(extra)
        self.rows[0]["_request"] = (2,)
        def stopped():
            self.s.epoch += 1
            self.s.standing = None
            return False
        watch.reachable = stopped
        self.assertIsNone(self.poll())
        self.assertFalse(watch.partial_notice or watch.announcement)
        self.adapter.send.assert_not_called()

    def test_a_blocker_past_the_deep_limit_is_not_an_all_clear(self):
        self.incomplete(501, False)

    def test_a_failed_deep_read_is_not_an_all_clear(self):
        self.incomplete(81, True)


class ManagementRecovery(unittest.TestCase):
    """One poll at a time. No real clock, connection probe or planner."""
    def setUp(self):
        self.enterContext(patch.object(horizon, "time", Fake(time=lambda: 1000., monotonic=lambda: 1000.)))
        self.part = Fake(known=[], fresh=0., look=lambda wait: self.rows)
        self.part.session_cache = lambda: self.part.known
        self.part.poll_sessions = lambda pending, wait: self.part.look(wait)
        self.p = pilot.TerpPilot(None, None, None)
        self.p.host = Fake(addons={"agents": self.part}, owner=lambda do: self.part if do == "agent" else None)
        self.s = Fake(host=self.p.host, terppilot=self.p, epoch=1, pending=False, dictation=Fake(on=False),
                      push=lambda **kw: None)

    @staticmethod
    def snapshot(**events):
        # None is offline, zero is working. A question has a timestamp or T3 request IDs.
        got = []
        for name, value in events.items():
            row = dict(app=name, id=name, state="needs_you" if value else "working", updated=value)
            if isinstance(value, tuple):
                row.update(updated=1, _request=value)
            got.append(dict(app=name, ok=value is not None, why="no reply", rows=[] if value is None else [row]))
        return got

    def poll(self, wake, **events):
        self.rows = self.snapshot(**events)
        self.s.jobs = Fake(get=Mock(side_effect=[queue.Empty, None]), empty=lambda: True)
        watch = self.s.standing
        job = watch.next_job(self.s)
        self.assertFalse(watch.error)
        self.assertEqual(job, (1, SESSIONS, [], watch) if wake else None)

    def test_a_missing_app_without_a_full_baseline_keeps_the_send_guard(self):
        self.rows = self.snapshot(codex=0, t3=0)
        self.rows[0]["partial"] = True
        watch = self.s.standing = horizon.Watch(1, SESSIONS, "sessions", self.s)
        self.assertEqual(watch.incomplete, {"codex"})
        self.poll(True, codex=None, t3=(123,))
        self.assertEqual(watch.due, {"t3"})
        self.assertEqual(watch.incomplete, {"codex"})
        self.assertFalse(watch.partial)
        self.assertIn("reconnect", watch.line)

    def outage(self, before, **events):
        self.rows = self.snapshot(**before)
        self.p.steps = [dict(do="agent", act="status")]
        watch = self.s.standing = horizon.Watch(1, SESSIONS, "sessions", self.s)
        self.poll(True, **events)
        self.assertTrue(watch.defer(Fake(host="test.invalid", port=443)))
        watch.reachable = lambda: True

    def test_recovery_checks_after_the_probe_even_with_a_recent_cache(self):
        self.outage(dict(claude=0), claude=1)
        self.part.known, self.part.fresh = self.rows, 999.
        self.poll(False, claude=0)
        self.assertIsNone(self.s.standing.outage)
        self.part.fresh = 0.
        self.poll(True, claude=2)

    def test_recovery_preserves_only_the_unread_app(self):
        self.outage(dict(claude=0, codex=0), claude=1, codex=1)
        self.poll(True, claude=1, codex=None)
        self.p.session_reads = {"claude"}
        self.s.standing = horizon.Watch(1, SESSIONS, "sessions", self.s, self.s.standing)
        self.poll(False, claude=1, codex=None)
        self.poll(True, claude=1, codex=1)
        self.assertEqual(self.s.standing.due, {"codex"})
        self.p.session_reads = {"claude", "codex"}
        self.s.standing = horizon.Watch(1, SESSIONS, "sessions", self.s, self.s.standing)
        self.poll(False, claude=1, codex=1)

    def test_recovery_does_not_promote_an_old_t3_question(self):
        self.outage(dict(claude=0, t3=("a", "b")), claude=1, t3=("a", "b"))
        self.poll(False, claude=0, t3=("b",))
        self.assertIsNone(self.s.standing.outage)
        self.poll(True, claude=0, t3=("b", "c"))
        self.assertEqual(self.s.standing.due, {"t3"})

    def test_recovery_drops_only_the_cleared_t3_question(self):
        self.outage(dict(t3=("old",)), t3=("new", "old"))
        self.poll(False, t3=("old",))
        self.assertIsNone(self.s.standing.outage)
        self.poll(True, t3=("old", "other"))
        self.assertEqual(self.s.standing.due, {"t3"})

    def test_recovery_discards_pre_probe_reads_but_keeps_a_new_slow_ticket(self):
        self.outage(dict(claude=0, codex=0), claude=1, codex=0)
        watch = self.s.standing
        watch.pending_reads["claude"] = object()
        pending_seen = []
        after = object()
        def poll(pending, wait):
            pending_seen.append(pending.pop("claude", None))
            if len(pending_seen) == 1:
                pending["claude"] = after
            return self.rows
        self.part.poll_sessions = poll
        self.poll(False, claude=None, codex=0)
        self.poll(True, claude=1, codex=0)
        self.assertEqual(pending_seen, [None, after])
        self.assertEqual(watch.due, {"claude"})

    def test_a_failed_probe_revokes_recovery_while_the_first_app_is_offline(self):
        for typed in (False, True):
            with self.subTest(typed=typed), patch.object(horizon.time, "monotonic", return_value=1000.) as clock, \
                    patch.object(app.line, "reaches", side_effect=[True, False, True]) as probe:
                self.rows = self.snapshot(codex=0, t3=0)
                self.p.steps = []
                watch = self.s.standing = horizon.Watch(1, SESSIONS, "sessions", self.s)
                self.poll(True, codex=1, t3=0)
                self.assertTrue(watch.defer(Fake(host="test.invalid", port=443)))

                # The planner answers the probe, but Codex cannot confirm its question yet.
                clock.return_value = 1010.
                if typed:
                    self.rows = self.snapshot(codex=None, t3=0)
                    order = (1, "What time is it?", [], None)
                    self.s.jobs = Fake(get=Mock(side_effect=[queue.Empty, order]), empty=lambda: False)
                    self.assertEqual(watch.next_job(self.s), order)
                else:
                    self.poll(False, codex=None, t3=0)
                clock.return_value = 1020.
                self.poll(False, codex=None, t3=0)
                self.assertEqual(probe.call_count, 1)
                self.assertTrue(watch.reconnected)  # no probe due yet

                # A new T3 question arrives during an actual failed probe.
                clock.return_value = 1030.
                self.poll(False, codex=None, t3=("new",))
                self.assertFalse(watch.reconnected or watch.resumed)
                clock.return_value = 1040.
                self.poll(False, codex=1, t3=("new",))
                self.assertEqual(probe.call_count, 2)
                clock.return_value = 1070.
                self.poll(True, codex=1, t3=("new",))
                self.assertEqual(watch.due, {"codex", "t3"})
                self.assertEqual(probe.call_count, 3)
                self.assertTrue(watch.resumed)
                self.poll(False, codex=1, t3=("new",))

    def test_recovery_does_not_retry_after_dispatch_loses_its_receipt(self):
        self.outage(dict(claude=0, codex=0), claude=1, codex=0)
        self.poll(True, claude=1, codex=0)
        self.p.tracking_sessions, self.p.session_action = True, False
        self.p.session_reads = {"codex"}  # Claude dropped during the planner's read.
        sent = []
        def dispatch(step, window):
            sent.append(step["to"])
            raise TimeoutError("lost receipt")
        self.part.serve = dispatch
        with self.assertRaisesRegex(pilot.Stop, "lost receipt"):
            self.p.serve(dict(do="agent", act="send", to="Claude", text="Continue"), None)
        self.assertEqual(sent, ["Claude"])
        self.assertTrue(self.p.session_action)
        self.assertEqual([step["act"] for step in self.p.steps], ["status"])
        self.s.standing = horizon.Watch(1, SESSIONS, "sessions", self.s, self.s.standing)
        self.poll(False, claude=1, codex=0)
        self.poll(True, claude=2, codex=0)


class SessionAging(unittest.TestCase):
    """Cross the adapter's actual freshness boundary between two polls."""
    def setUp(self):
        from agent_connect import core
        finished = 1_900_000_000
        self.before = finished + core.FRESH - 5
        self.enterContext(patch.object(core, "time", Fake(time=lambda: self.now)))
        self.other = dict(id="other", state="working", updated=finished)
        def look(wait):
            old = dict(id="old", state=core.rest_state(finished), updated=finished)
            return [dict(app="claude", ok=True, rows=[old, dict(self.other)])]
        part = Fake(known=[], fresh=0., look=look)
        self.s = Fake(host=Fake(addons={"agents": part}), epoch=1, pending=False, dictation=Fake(on=False),
                      terppilot=Fake(steps=[], written=str), push=lambda **kw: None)

    def start(self, goal):
        self.now = self.before
        self.other.update(state="working")
        self.s.standing = horizon.Watch(1, goal, "sessions", self.s)
        return self.s.standing

    def poll(self):
        self.now += 10
        self.s.jobs = Fake(get=Mock(side_effect=[queue.Empty, None]), empty=lambda: True)
        return self.s.standing.next_job(self.s)

    def test_only_aging_then_a_real_question(self):
        for goal in (SESSIONS, "Watch all my sessions until I say stop"):
            with self.subTest(goal=goal):
                watch = self.start(goal)
                self.assertIsNone(self.poll())
                self.assertIsNone(self.poll())
                self.other.update(state="needs_you")
                self.assertEqual(self.poll(), (1, goal, [], watch))
                self.assertFalse(watch.error)
                if watch.local_alerts:
                    self.assertIn("needs you", watch.announcement)

    def test_aging_does_not_hide_a_simultaneous_change(self):
        for state in ("needs_you", "idle"):
            with self.subTest(state=state):
                watch = self.start(SESSIONS)
                self.other.update(state=state)
                self.assertEqual(self.poll(), (1, SESSIONS, [], watch))
                self.assertFalse(watch.error)
                self.assertEqual(watch.due, {"claude"} if state == "needs_you" else set())


class Calls(unittest.TestCase):
    def begin(self, w, plan):
        s = session(w, plan)
        def close():
            s.jobs.put(None)
            s.worker.join(1)
            self.assertFalse(s.worker.is_alive())
            self.assertEqual(s.failures, [])
        self.addCleanup(close)
        return s

    def until(self, s, check):
        end = time.monotonic() + 8
        while not check() and not s.failures and time.monotonic() < end:
            time.sleep(.01)
        self.assertTrue(check(), (s.failures, s.pushed[-2:], [r for k, r in s.records if k == "result"][-1:]))

    def test_live_call(self):
        w = Stage(True)
        s = self.begin(w, lambda t: play(w))
        s.jobs.put((s.epoch, GAME, [("user", GAME)], None))
        self.until(s, lambda: any(m.get("status") for m in s.pushed))
        self.assertEqual(s.pushed[-1]["status"], "done")
        self.assertEqual(len(w.did), 14)

    def test_spanish_hint_labels_do_not_include_music_tracks(self):
        for label in ("Obtener una pista", "PEDIR UNA PISTA", "Mostrar una pista…", "Solicitar una pista"):
            self.assertTrue(pilot.chess_help(dict(do="click"), dict(label=label)), label)
            self.assertTrue(pilot.chess_help(dict(do="point", target=label), {}), label)
            self.assertTrue(pilot.chess_help(dict(do="menu", path=["Juego", label]), {}), label)
        for label in ("Pista", "Reproducir pista", "Mostrar una pista de audio", "Detalles", "b6"):
            self.assertFalse(pilot.chess_help(dict(do="click"), dict(label=label)), label)

    def test_fair_play_blocks_a_fresh_hint_after_live_steering(self):
        w = Stage(True)
        hint = len(w.rows) + 1
        w.rows[hint] = dict(w.rows[1], id=hint, label="Get a hint")
        def plan(prompt):
            if len(s.terppilot.brain.prompts) == 1:
                s.onset = time.perf_counter()
                s.deliver_turn("Play faster without cheating.", s.onset, s.epoch, s.speech_cut, None)
                return play(w)  # discarded when the restriction arrives
            if w.did:
                return [dict(do="ask", say="Already clicked.")]
            return [dict(do="click", id=hint), dict(do="look")]
        s = self.begin(w, plan)
        s.ears.level, s.near, s.outcome = .08, .08, None
        s.jobs.put((s.epoch, GAME, [("user", GAME)], None))
        self.until(s, lambda: any(m.get("status") for m in s.pushed))
        self.assertIn("No engines", s.terppilot.brain.prompts[1])
        self.assertIn("Act promptly", s.terppilot.brain.prompts[1])
        self.assertEqual(w.did, [])
        self.assertEqual(s.pushed[-1]["status"], "ask")

    def test_fair_play_at_final_dispatch_replans_before_any_click_or_drag(self):
        for pending in ("square", "hint", "drag"):
            with self.subTest(pending=pending):
                w = Stage(True)
                hint = len(w.rows)
                w.rows[hint + 1] = dict(w.rows[hint], id=hint + 1)  # Stage marks the last row after a move
                w.rows[hint] = dict(w.rows[1], id=hint, label="Get a hint")
                prompts = []
                selected = [] if pending == "drag" else ["Square " + PLAY[0]]
                def steer():
                    if len(prompts) == 1 + len(selected) and not s.terppilot.live_task.hints[0]:
                        s.onset = time.perf_counter()
                        s.deliver_turn("Without cheating.", s.onset, s.epoch, s.speech_cut, None)
                def plan(prompt):
                    prompts.append((prompt, list(w.did)))
                    if len(prompts) > 1 + len(selected):
                        return [dict(do="ask", say="Continue?")]
                    if pending == "drag":
                        a, b = [w.buttons.index(name) + 1 for name in PLAY[:2]]
                        return [{"do": "drag", "from": a, "to": b}, dict(do="look")]
                    if pending == "hint" and w.did:
                        return [dict(do="click", id=hint), dict(do="look")]
                    return play(w)
                s = self.begin(w, plan)
                s.ears.level, s.near, s.outcome = .08, .08, None
                if pending == "drag":
                    def serve(step, window):
                        pair = [window.rows[step[k]] for k in ("from", "to")]
                        steer()
                        step.before_drag(*(window.point(row) for row in pair))
                        window.did.extend(row["label"] for row in pair)
                    part = Fake(DO={"drag"}, serve=serve)
                    s.terppilot.host = Fake(addons={"strokes": part}, owner=lambda do: part if do == "drag" else None)
                else:
                    w.stir = steer
                s.jobs.put((s.epoch, GAME, [("user", GAME)], None))
                self.until(s, lambda: any(m.get("status") for m in s.pushed))
                self.assertIn("No engines", prompts[-1][0])
                self.assertEqual(prompts[-1][1], selected)
                self.assertEqual(w.did, selected)
                self.assertEqual(s.pushed[-1]["status"], "ask")

    def test_speaking_during_a_move_keeps_the_board_and_drops_the_outdated_action(self):
        w = Stage(True)
        prompts = []
        def plan(prompt):
            prompts.append(prompt)
            if len(prompts) == 2:
                # Only the source has been clicked. A delayed old answer
                # cannot press the wrong square or start another match.
                for text in ("Without cheating.", "Faster, bro."):
                    s.onset = time.perf_counter()
                    s.deliver_turn(text, s.onset, s.epoch, s.speech_cut, None)
                return [dict(do="click", id=w.buttons.index("d5") + 1)]
            return play(w)
        s = self.begin(w, plan)
        s.ears.level, s.near, s.outcome = .08, .08, None
        s.jobs.put((s.epoch, GAME, [("user", GAME)], None))
        self.until(s, lambda: any(m.get("status") for m in s.pushed))
        self.assertEqual(s.pushed[-1]["status"], "done", s.records[-4:])
        self.assertEqual(w.did, ["Square " + x for x in PLAY])
        self.assertIn("No engines", prompts[2])
        self.assertIn("Act promptly", prompts[2])
        self.assertIsNone(s.terppilot.live_task)
        self.assertTrue(s.jobs.empty())

    def report_call(self, now=horizon.REPORT_READY, hold=False, status="done"):
        """Use the live request queue and scripted board evidence, without a speaker or a planner."""
        book = self.enterContext(patch.object(app.sent, "BOOK", app.sent.Book()))
        s = self.begin(Stage(True), None)
        goal = "Play chess. Report the score when I get back."
        if now != horizon.REPORT_READY:
            goal = "Play chess. Tell me who won. Report the score when I get back."
        x = Fake(s=s, goal=goal, later="The final score is 0-1.", book=book, calls=[], spoken=[],
                 noted=[], helped=[], returned=[], finished=[], release=threading.Event())
        self.addCleanup(x.release.set)
        def run(task, *args, **kwargs):
            x.calls.append(task)
            if task != goal:
                return dict(status="answer", say="Ordinary answer.", calls=0)
            if hold and not x.release.wait(3):
                raise AssertionError("the test did not finish the game")
            return dict(status=status, say=now, on_return=x.later, steps=[], calls=1)
        s.terppilot.run = run
        s.tell = s.speak = x.spoken.append
        s.host.addons["hello"] = Fake(helped=lambda r: x.helped.append(repr(r)) or r)
        s.host.noted = lambda task, r: x.noted.append((task, repr(r)))
        s.rests = lambda: x.finished.append(s.job[1])
        s.aside = lambda: False
        # Capture what actually goes back to the caller, before any later mutation.
        put = app.Errand.put
        def reply(back, result):
            x.returned.append(repr(result))
            put(back, result)
        self.enterContext(patch.object(app.Errand, "put", reply))
        return x

    def written_report(self, s, text):
        def write():
            try:
                s.written(text)
            except Exception as e:
                s.failures.append(e)
        typed = threading.Thread(target=write, daemon=True)
        typed.start()
        typed.join(3)
        self.assertFalse(typed.is_alive(), text)
        self.assertFalse(s.failures, s.failures)

    def no_report_in_history(self, x):
        for channel in (x.helped, x.noted, x.returned, x.s.records, x.s.recent,
                        x.s.outcome, [vars(r) for r in x.book.list]):
            self.assertNotIn("0-1", repr(channel))
            self.assertNotIn("on_return", repr(channel))

    def still_private(self, x):
        self.assertEqual(x.s.chess_report, x.later)
        self.no_report_in_history(x)
        self.assertNotIn("0-1", repr((x.spoken, x.s.pushed)))
        self.assertNotIn("on_return", repr(x.s.pushed))

    def test_failed_win_goal_keeps_a_verified_report_private(self):
        x = self.report_call(status="fail")
        self.written_report(x.s, x.goal)
        self.until(x.s, lambda: x.finished == [x.goal])
        self.assertIn("fail", repr(x.returned))
        self.still_private(x)
        self.written_report(x.s, "I'm back")
        self.until(x.s, lambda: x.later in x.spoken)
        self.assertFalse(x.s.chess_report)
        self.assertEqual(x.calls, [x.goal])

    def test_written_chess_report_waits_for_a_local_return(self):
        x = self.report_call()
        s = x.s
        self.written_report(s, x.goal)
        self.until(s, lambda: x.finished == [x.goal])
        self.assertTrue(x.returned)
        self.assertEqual(x.spoken, [])
        self.still_private(x)
        self.written_report(s, "Tell Pat I’m back")
        self.until(s, lambda: x.finished[-1] == "Tell Pat I’m back")
        self.still_private(x)
        for text, phone, waits in (("I’m back", True, False), ("Tell me the chess score", False, True)):
            back = app.Errand()
            back.phone, back.waits = phone, waits
            s.jobs.put((s.epoch, text, [], back))
            back.get(timeout=2)
            self.until(s, lambda: x.finished[-1] == text)
            self.still_private(x)
        before = list(x.calls)
        helped = list(x.helped)
        self.written_report(s, "Tell me the chess score")
        self.until(s, lambda: x.later in x.spoken)
        self.assertEqual(s.chess_report, "")
        self.assertEqual(x.spoken.count(x.later), 1)
        self.assertEqual(x.calls, before)
        self.assertEqual(x.helped, helped)
        self.no_report_in_history(x)

    def test_return_queued_during_chess_delivers_once_without_a_planner(self):
        x = self.report_call(hold=True)
        s = x.s
        s.jobs.put((s.epoch, x.goal, [], None))
        self.until(s, lambda: bool(x.calls))
        s.jobs.put((s.epoch, "I’m back", [], None))
        x.release.set()
        self.until(s, lambda: x.later in x.spoken)
        self.assertEqual(x.calls, [x.goal])
        self.assertEqual(x.spoken, [x.later])
        self.assertEqual(s.chess_report, "")
        self.no_report_in_history(x)
        self.written_report(s, "Tell me the chess score")
        self.until(s, lambda: x.finished[-1] == "Tell me the chess score")
        self.assertEqual(x.spoken.count(x.later), 1)

    def test_stop_discards_only_the_remaining_chess_report(self):
        x = self.report_call("Black won.")
        s = x.s
        s.jobs.put((s.epoch, x.goal, [], None))
        self.until(s, lambda: x.finished == [x.goal])
        self.assertEqual(x.spoken, ["Black won."])
        self.still_private(x)
        s.written("stop")
        self.assertEqual(s.chess_report, "")
        self.assertEqual(x.calls, [x.goal])
        self.assertNotIn(x.later, x.spoken)

    def test_forgetting_during_chess_cannot_restore_the_score(self):
        x = self.report_call(hold=True)
        s = x.s
        s.jobs.put((s.epoch, x.goal, [], None))
        self.until(s, lambda: bool(x.calls))
        s.forget_chess(time.time() - 600)
        x.release.set()
        self.until(s, lambda: x.finished == [x.goal])
        self.assertFalse(s.chess_report)
        self.assertNotIn(horizon.REPORT_READY, repr(s.pushed))
        self.assertNotIn("0-1", repr((x.spoken, s.pushed)))
        self.no_report_in_history(x)

    def test_a_game_finishing_after_stop_cannot_file_a_report(self):
        x = self.report_call(hold=True)
        s = x.s
        s.jobs.put((s.epoch, x.goal, [], None))
        self.until(s, lambda: bool(x.calls))
        s.written("stop")
        x.release.set()
        self.until(s, lambda: x.finished == [x.goal])
        self.assertEqual(s.chess_report, "")
        self.assertNotIn(x.later, x.spoken)
        self.assertNotIn("0-1", repr((x.noted, s.records, s.pushed)))

    def stop_during_chess_return(self, at_receipt):
        x = self.report_call()
        s = x.s
        self.written_report(s, x.goal)
        self.until(s, lambda: x.finished == [x.goal])
        self.still_private(x)
        before = s.epoch
        # Stop just after the worker claims the result, or just after it
        # records the receipt. Neither a callback nor the voice may get it.
        owner, method = (x.book, "over") if at_receipt else (app.deck, "alone")
        original = getattr(owner, method)
        def interrupted(*args, **kwargs):
            result = original(*args, **kwargs)
            s.stop()
            return result
        with patch.object(owner, method, interrupted):
            self.written_report(s, "I’m back")
            self.until(s, lambda: x.finished[-1] == "I’m back")
        self.assertEqual(s.epoch, before + 1)
        self.assertEqual(s.chess_report, "")
        self.assertEqual(x.calls, [x.goal])
        self.assertEqual(x.helped, [])
        self.assertNotIn("0-1", repr((x.spoken, s.pushed)))
        self.no_report_in_history(x)

    def test_stop_after_claiming_a_chess_report_suppresses_it(self):
        self.stop_during_chess_return(at_receipt=False)

    def test_stop_at_the_chess_receipt_cannot_speak_the_result(self):
        self.stop_during_chess_return(at_receipt=True)

    def test_double_escape_discards_an_idle_chess_report(self):
        x = self.report_call()
        s = x.s
        self.written_report(s, x.goal)
        self.until(s, lambda: x.finished == [x.goal])
        self.still_private(x)
        with patch.object(app.native, "since", return_value=1):
            s.escape([time.perf_counter() - .15])
        self.assertEqual(s.chess_report, "")
        self.assertEqual(x.spoken, [])
        self.no_report_in_history(x)

    def test_an_immediate_second_game_supersedes_the_pending_score(self):
        x = self.report_call()
        s = x.s
        self.written_report(s, x.goal)
        self.until(s, lambda: x.finished == [x.goal])
        self.still_private(x)
        next_game = "Play chess. Report the final score."
        previous = s.terppilot.run
        def run(task, *args, **kwargs):
            if task == next_game:
                return dict(status="done", say="White won 1-0.", steps=[], proof=[dict(shows="1-0")], calls=1)
            return previous(task, *args, **kwargs)
        s.terppilot.run = run
        self.written_report(s, next_game)
        self.until(s, lambda: x.finished[-1] == next_game)
        self.assertEqual(s.chess_report, "")
        self.assertTrue(any("1-0" in m.get("text", "") for m in s.pushed))
        self.written_report(s, "I’m back")
        self.until(s, lambda: x.finished[-1] == "I’m back")
        self.assertNotIn("0-1", repr((x.spoken, s.pushed)))
        self.no_report_in_history(x)

    def test_an_unverified_session_result_does_not_get_swallowed(self):
        for state, ending in (("needs_you", dict(do="done")), ("done", dict(do="done", say="I sent a reply.")),
                              ("done", dict(do="done", expect=[dict(shows="sent")])), ("done", dict(do="fail", say="Offline."))):
            with self.subTest(state=state, ending=ending):
                w = Stage()
                row = dict(app="codex", id="three", state="working", updated=0)
                s = self.begin(w, lambda t: [ending.copy()] if row["state"] != "working" else "look wait\n")
                s.host.addons["agents"] = Fake(known=[dict(app="codex", ok=True, rows=[row])], fresh=time.time())
                s.jobs.put((s.epoch, SESSIONS, [], None))
                self.until(s, lambda: s.standing)
                before = s.standing
                row["state"] = state
                self.until(s, lambda: s.standing is not before)
                self.assertIsNone(s.standing)
                self.assertFalse(w.did)

    def reply_card(self, once=False):
        """Real worker, watch and approval card. Only the sessions, planner and card wait are simulated."""
        import agents
        goal = ("Send a reply to the session that needs me" if once else
                "Handle all my sessions and run everything while I'm gone until I tell you to stop")
        rows = [dict(app="codex", id=name.lower(), title=name, state="working", updated=1)
                for name in ("Billing", "Search")]
        x = Fake(cards=[], sent=[], polls=0, release=threading.Event(), rows=rows)
        def look(wait):
            x.polls += 1
            return [dict(app="codex", ok=True, rows=[dict(row) for row in rows])]
        def serve(step, window):
            if step["act"] == "status":
                step.observe(look(0))
                return "Waiting: " + ", ".join(r["title"] for r in rows if r["state"] == "needs_you")
            agent.allow(step["text"], step["to"], "codex")
            x.sent.append(step["to"])
            return "Sent."
        def reply(name):
            return dict(do="agent", act="send", to=name, text="Continue with the tests")
        def plan(text):
            n = len(s.terppilot.brain.prompts)
            if n == 1:
                return "look wait\n"
            action = dict(do="agent", act="status") if n % 2 == 0 else reply(rows[1 if n > 3 else 0]["title"])
            return [action, dict(do="look")]
        self.enterContext(patch.dict(app.access.wants, reader="off", answer="usual", patience="usual"))
        self.enterContext(patch.object(app.agentlog, "answered"))
        s = x.s = self.begin(Stage(), plan)
        self.addCleanup(x.release.set)
        s.asking, s.showing = threading.Lock(), threading.RLock()
        s.speakers, s.lastly, s.speaking = Fake(others=lambda: False), "", False
        s.terppilot.host, s.host.s, s.host.terppilot = s.host, s, s.terppilot
        def approve(*args, **kwargs):
            yes = s.approve(*args, **kwargs)
            s.unanswered = True  # another question timing out must not turn an explicit No into expiry
            return yes
        s.host.approve = approve
        s.host.said = s.host.order = goal
        s.host.stop = lambda *a, **k: None
        agent = agents.Agents.__new__(agents.Agents)
        agent.host = s.host
        part = Fake(known=[], fresh=0., DO={"agent"}, look=look, serve=serve)
        s.host.addons["agents"] = part
        s.host.owner = lambda do: part if do == "agent" else None
        s.host.quick = lambda text, window: reply("Billing") if once else None
        def push(**m):
            s.pushed.append(m)
            if m.get("t") == "hold":
                done = s.pending["done"]
                done.wait = lambda timeout: x.release.wait(3) and done.is_set()
                x.cards.append(m)
        s.push = push
        x.results = lambda: [r["status"] for k, r in s.records if k == "result"]
        s.jobs.put((s.epoch, goal, [], None))
        if not once:
            self.until(s, lambda: s.standing)
            rows[0].update(state="needs_you", updated=2)
        self.until(s, lambda: x.cards)
        return x

    def test_management_reply_timeout_keeps_watching_other_sessions(self):
        x = self.reply_card()
        s = x.s
        x.release.set()  # nobody answered the first card
        self.until(s, lambda: len(x.results()) >= 2)
        self.assertEqual(x.results(), ["watching", "watching"])
        self.assertIsNone(s.pending)
        self.assertIn("timed out", [r["say"] for k, r in s.records if k == "result"][-1])
        self.assertTrue(s.standing)
        polls = x.polls
        self.until(s, lambda: x.polls >= polls + 3)
        self.assertEqual((len(s.terppilot.brain.prompts), len(x.cards), x.sent), (3, 1, []))
        x.release.clear()
        x.rows[1].update(state="needs_you", updated=2)
        self.until(s, lambda: len(x.cards) >= 2)
        self.assertEqual([c["item"] for c in x.cards], ["Billing", "Search"])
        s.pending["shown"] -= s.pending["reads"] + 1  # beyond the accidental double-click guard
        s.clicked(True, x.cards[0]["of"])  # a delayed click must not answer the new card
        self.assertFalse(s.pending["done"].is_set())
        s.clicked(False, x.cards[1]["of"])
        x.release.set()
        self.until(s, lambda: len(x.results()) >= 3)
        self.assertEqual(x.results()[-1], "declined")
        self.assertFalse(s.standing)
        self.assertFalse(x.sent)

    def test_management_reply_no_stop_and_one_shot_do_not_resume(self):
        for answer in ("no", "too late", "stop", "one shot"):
            with self.subTest(answer=answer):
                once = answer == "one shot"
                x = self.reply_card(once)
                s = x.s
                if answer == "no":
                    s.clicked(False, x.cards[0]["of"])
                elif answer == "too late":
                    s.answer(False, "too late")
                elif answer == "stop":
                    s.stop()
                x.release.set()
                self.until(s, lambda: len(x.results()) >= (1 if once else 2))
                self.assertEqual(x.results()[-1], "stopped" if answer == "stop" else "declined")
                self.assertFalse(s.standing)
                self.assertEqual((len(x.cards), x.sent), (1, []))

    def disconnected_watch(self, action="", lost=False, retry_fails=False, *, completing=False, approval=False):
        """A real returning management job. Only its planner, agent and clock are synthetic."""
        x = Fake(now=1000., up=False, probes=[], waits=[], calls=[], actions=[], local=[], hold=threading.Event())
        x.row = dict(app="codex", id="editor", state="working", updated=0)
        rows = [x.row]
        if completing or approval:
            x.other = dict(x.row, id="reviewer")
            rows.append(x.other)
        if approval:
            x.other.update(state="needs_you", _request=(("waitingOnApproval", "first"),))
        failure_call = 3 if approval else 2  # let the planner see the initial status first
        part = Fake(known=[], fresh=0., DO={"agent"})
        part.look = lambda wait: [dict(app="codex", ok=True, rows=[dict(r) for r in rows])]
        def serve(step, window):
            x.actions.append(step["act"])
            if step["act"] == "status":
                step.observe(part.look(0))
                return "One waiting."
            if lost:
                raise TimeoutError("the agent may have received it")
            return "Accepted."
        part.serve = serve
        def probe(*args, **kwargs):
            x.probes.append(x.now)
            return x.up
        class Away(app.line.Away):
            def back(self, wait, enough=lambda: False):
                x.waits.append(wait)
                return not enough() and probe()
        class Planner(Script):
            def ask(self, text, on_text=None, picture=None):
                x.calls.append(text)
                if len(x.calls) == failure_call:
                    if not x.hold.wait(4):
                        raise AssertionError("the test never released the planner")
                    if action:
                        on_text(json.dumps(dict(do="agent", act=action, to="Editor", text="Continue")) + "\n")
                    raise Away(("test", "test.invalid", 443))
                if retry_fails and len(x.calls) > failure_call:
                    raise Away(("test", "test.invalid", 443))
                return super().ask(text, on_text, picture)
            def kill(self):
                self.close()
        def brain():
            return Planner(lambda _: [dict(do="agent", act="status"), dict(do="look")]
                           if approval and len(x.calls) == 1 else "look wait\n")
        self.enterContext(patch.object(app.line, "reaches", probe))
        self.enterContext(patch.object(horizon, "time", Fake(time=time.time, monotonic=lambda: x.now, sleep=time.sleep)))
        s = x.s = self.begin(Stage(), None)
        self.addCleanup(x.hold.set)
        s.new_brain, s.terppilot.brain = brain, brain()
        s.spare = Fake(gave_up=lambda role, e, old: e, planner=lambda *args: None)
        s.terppilot.mend, s.terppilot.host = s.mend, s.host
        clock = Fake(DO={"clock"}, serve=lambda step, window: x.local.append(x.up) or "It is noon.")
        s.host.addons.update(agents=part, clock=clock)
        s.host.owner = lambda do: s.host.addons.get("agents" if do == "agent" else do)
        s.host.quick = lambda text, window: dict(do="clock") if text == "What time is it?" else None
        get = s.jobs.get
        def get_after(block=True, timeout=None):
            try:
                return get(block, timeout)
            except queue.Empty:
                x.now += timeout
                raise
        s.jobs.get = get_after
        s.jobs.put((s.epoch, SESSIONS, [], None))
        self.until(s, lambda: s.standing)
        x.row.update(state="done" if completing else "needs_you", updated=1)
        self.until(s, lambda: len(x.calls) == failure_call)
        return x

    def test_completion_outage_with_an_already_reported_approval(self):
        x = self.disconnected_watch(completing=True, approval=True)
        s = x.s
        x.hold.set()
        self.until(s, lambda: not s.standing or len(x.probes) >= 2)
        self.assertTrue(s.standing)
        self.assertIn("One waiting.", x.calls[1])
        self.assertFalse(s.standing.no_alerts())  # still not an all-clear
        self.assertFalse(s.standing.alerts or s.standing.due)
        x.up = True
        back = x.now
        self.until(s, lambda: not s.standing or x.now >= back + 120)
        self.assertTrue(s.standing)
        self.assertEqual(len(x.calls), 3)
        x.other.update(_request=(("waitingOnApproval", "second"),))
        self.until(s, lambda: not s.standing or len(x.calls) >= 4)
        asked = x.now
        self.until(s, lambda: not s.standing or x.now >= asked + 120)
        self.assertTrue(s.standing)
        self.assertEqual(len(x.calls), 4)
        self.assertEqual(x.actions, ["status"])
        s.stop()
        self.assertFalse(s.standing)

    def test_management_outage_on_completion_keeps_watching_other_sessions(self):
        x = self.disconnected_watch(completing=True)
        s = x.s
        start = x.now
        x.hold.set()
        self.until(s, lambda: not s.standing or x.now >= start + 120)
        self.assertTrue(s.standing)
        self.assertEqual(len(x.calls), 2)
        self.assertEqual(s.standing.last["codex"], {("editor", "done", None), ("reviewer", "working", None)})

        # Reconnecting alone must not replay the completed job.
        x.up = True
        back = x.now
        self.until(s, lambda: not s.standing or x.now >= back + 120)
        self.assertTrue(s.standing)
        self.assertEqual(len(x.calls), 2)
        x.other.update(state="needs_you", updated=2)
        self.until(s, lambda: len(x.calls) >= 3 or not s.standing)
        asked = x.now
        self.until(s, lambda: not s.standing or x.now >= asked + 120)
        self.assertTrue(s.standing)
        self.assertIn(("reviewer", "needs_you", 2), s.standing.last["codex"])
        self.assertEqual(len(x.calls), 3)
        self.assertEqual(x.actions, [])

    def test_another_session_can_ask_while_a_completion_is_offline(self):
        x = self.disconnected_watch(completing=True)
        s = x.s
        x.hold.set()
        self.until(s, lambda: not s.standing or len(x.probes) >= 2)
        self.assertTrue(s.standing)
        x.other.update(state="needs_you", updated=2)
        question = x.now
        self.until(s, lambda: not s.standing or x.now >= question + 120)
        self.assertTrue(s.standing)
        self.assertEqual(len(x.calls), 2)
        x.up = True
        self.until(s, lambda: len(x.calls) >= 3 or not s.standing)
        back = x.now
        self.until(s, lambda: not s.standing or x.now >= back + 120)
        self.assertTrue(s.standing)
        self.assertEqual(len(x.calls), 3)
        self.assertEqual(x.actions, [])

    def test_management_outage_yields_to_typing_and_resumes_once(self):
        x = self.disconnected_watch()
        s = x.s
        typed = threading.Thread(target=s.written, args=("What time is it?",), daemon=True)
        typed.start()
        self.until(s, lambda: not s.jobs.empty())
        x.hold.set()
        typed.join(2)
        self.assertFalse(typed.is_alive())
        self.assertEqual(x.local, [False])
        self.assertTrue(s.standing)
        start = x.now
        self.until(s, lambda: x.now >= start + 660)
        self.assertEqual(len(x.calls), 2)
        self.assertTrue(x.probes)
        self.assertLess(max(x.waits, default=0), 10)
        x.up = True
        self.until(s, lambda: len(x.calls) >= 3)
        self.assertIn(SESSIONS, x.calls[-1])
        recovered = x.now
        self.until(s, lambda: x.now >= recovered + 120)
        self.assertTrue(s.standing)
        self.assertEqual(len(x.calls), 3)
        self.assertEqual(x.actions, [])

    def test_management_outage_reachable_port_does_not_mean_paid_retries(self):
        x = self.disconnected_watch("status", retry_fails=True)
        s = x.s
        x.hold.set()
        self.until(s, lambda: len(x.probes) >= 2 or not s.standing)
        self.assertTrue(s.standing)
        self.assertEqual(x.actions, ["status"])
        x.up = True
        self.until(s, lambda: len(x.calls) >= 3 and not s.active)
        failed = x.now
        self.until(s, lambda: not s.standing or x.now >= failed + 660)
        self.assertEqual(len(x.calls), 3)
        self.assertEqual(x.actions, ["status"])

    def test_management_outage_does_not_revive_a_stale_alert(self):
        for change in ("stop", "replaced", "cleared"):
            with self.subTest(change=change):
                x = self.disconnected_watch()
                s = x.s
                x.hold.set()
                self.until(s, lambda: len(x.probes) >= 2 or not s.standing)
                self.assertTrue(s.standing)
                if change == "stop":
                    s.written("stop")
                elif change == "replaced":
                    s.host.addons["agents"] = Fake(**vars(s.host.addons["agents"]))
                else:
                    x.row.update(state="working", updated=2)
                x.up = True
                if change == "cleared":
                    after = x.now
                    self.until(s, lambda: x.now >= after + 120)
                    self.assertTrue(s.standing)
                    s.stop()
                else:
                    self.until(s, lambda: not s.standing)
                self.assertEqual(len(x.calls), 2)

    def test_management_outage_after_dispatch_does_not_replay(self):
        for action, lost in (("send", False), ("ask", True)):
            with self.subTest(action=action, lost=lost):
                x = self.disconnected_watch(action, lost)
                s = x.s
                x.hold.set()
                self.until(s, lambda: x.actions and not s.active)
                x.up = True
                after = x.now
                self.until(s, lambda: not s.standing or x.now >= after + 120)
                self.assertEqual(x.actions, [action])
                self.assertEqual(len(x.calls), 2)
                s.stop()

    def test_aging_does_not_call_an_offline_planner(self):
        state, reads = "done", []
        def look(wait):
            row = dict(app="claude", id="one", state=state, updated=1)
            reads.append(row["state"])
            return [dict(app="claude", ok=True, rows=[row])]
        def plan(text):
            if state == "idle":
                raise app.line.Away(("test", "test.invalid", 443))
            return "look wait\n"
        self.enterContext(patch.object(app.line, "reaches", return_value=False))
        s = self.begin(Stage(), plan)
        s.host.addons["agents"] = Fake(known=[], fresh=0., look=look)
        prompts = s.terppilot.brain.prompts
        s.jobs.put((s.epoch, SESSIONS, [], None))
        self.until(s, lambda: s.standing)
        watch = s.standing
        state = "idle"
        self.until(s, lambda: not s.standing or reads.count("idle") >= 2)
        self.assertEqual(len(prompts), 1)
        self.assertIs(s.standing, watch)
        state = "needs_you"
        self.until(s, lambda: s.standing is not watch)
        self.assertTrue(s.standing)
        self.assertEqual(len(prompts), 2)
        self.assertIn("1 waiting", s.standing.line)

    def test_completing_one_session_does_not_end_the_watch(self):
        w = Stage()
        row = dict(app="codex", id="three", state="working", updated=0)
        def plan(text):
            return [dict(do="done")] if row["state"] == "done" else "look wait\n"
        s = self.begin(w, plan)
        s.host.addons["agents"] = Fake(known=[dict(app="codex", ok=True, rows=[row])], fresh=time.time())
        p = s.terppilot.brain.prompts
        s.jobs.put((s.epoch, SESSIONS, [], None))
        self.until(s, lambda: s.standing)
        before = s.standing
        row["state"] = "done"
        self.until(s, lambda: s.standing is not before)
        self.assertTrue(s.standing, (len(p), s.pushed[-1]))
        self.assertEqual(len(p), 2)
        again = s.standing
        row["state"] = "needs_you"
        self.until(s, lambda: s.standing is not again)
        self.assertTrue(s.standing)
        self.assertEqual(len(p), 3)
        self.assertIn("1 waiting", s.standing.line)
        self.assertFalse(w.did)
        s.written("stop")
        self.assertFalse(s.standing)

    def test_sessions(self):
        w = Stage()
        s = self.begin(w, lambda t: "answer \"Four.\"\n" if "two plus two" in t else "look wait\n")
        row = dict(app="codex", id="three", state="working", updated=0)
        part = Fake(known=[dict(app="codex", ok=True, rows=[row])], fresh=time.time())
        s.host.addons["agents"] = part
        p = s.terppilot.brain.prompts
        s.jobs.put((s.epoch, SESSIONS, [], None))
        self.until(s, lambda: s.standing)
        self.assertEqual(len(p), 1)
        self.assertNotIn("Practice", p[0])
        row["updated"] += 1
        time.sleep(.1)
        self.assertEqual(len(p), 1)
        before = s.standing
        moved = s.moved
        row["state"] = "needs_you"
        self.until(s, lambda: s.standing and s.standing is not before)
        self.assertEqual(len(p), 2)
        self.assertIn("1 waiting", s.standing.line)
        self.assertEqual(moved, s.moved)
        self.assertIn(SESSIONS, p[-1])
        self.assertIn("change was observed", p[-1])
        s.jobs.put((s.epoch, "What is two plus two?", [], None))
        self.until(s, lambda: any(m.get("text") == "Four." for m in s.pushed))
        self.assertTrue(s.at_work())
        s.written("stop")
        self.assertFalse(s.standing)
        row["state"] = "done"
        time.sleep(.12)
        self.assertEqual(len(p), 3)
        self.assertFalse(w.did)

    def test_typing_bar(self):
        w = Stage(True)
        s = self.begin(w, lambda t: play(w))
        thread = threading.Thread(target=s.written, args=(GAME,), daemon=True)
        thread.start()
        self.until(s, lambda: any(m.get("status") for m in s.pushed))
        thread.join(1)
        self.assertFalse(thread.is_alive())
        self.assertEqual(s.pushed[-1]["status"], "done")
        self.assertEqual(len(w.did), 14)

    def test_first_status_survives_a_change_while_the_planner_thinks(self):
        import agents
        for act, prefix in (("status", None), ("waiting", None), ("status", ""), ("waiting", "Manage my sessions")):
            with self.subTest(act=act, prefix=prefix):
                w, heard, changed = Stage(), [], threading.Event()
                row = dict(app="codex", id="local", state="working", title="Editor", updated=1)
                part = agents.Agents.__new__(agents.Agents)
                part.hub = Fake(apps=["codex"], list=lambda **kw: [dict(app="codex", ok=True, rows=[dict(row)])])
                part.private, part.veiled = lambda *args: False, lambda r: False
                part.known, part.fresh = [], 0.
                part.answers, part.kept, part.lock = {}, [], threading.RLock()
                part.asks = lambda r: ""
                part.about_these = lambda rows: None
                part.pool = Fake(map=map)
                part.show = lambda got: heard.append(got[0]["rows"][0]["state"])
                def plan(text):
                    if "came back" in text:
                        if not changed.is_set():
                            # An unrelated view can also refresh the shared cache.
                            row.update(state="needs_you", updated=2)
                            part.look()
                            part.fresh -= 11
                            changed.set()
                        return "look wait\n"
                    return [dict(do="agent", act=act), dict(do="look")]
                s = self.begin(w, plan)
                part.host = s.host
                s.host.addons["agents"] = part
                s.host.owner = lambda do: part if do == "agent" else None
                s.terppilot.host = s.host
                # The worker may start reading before the owner has finished speaking.
                head = app.Head(prefix) if prefix is not None else None
                if head:
                    self.assertTrue(head.over(SESSIONS))
                s.jobs.put((s.epoch, prefix if head else SESSIONS, [], head))
                self.until(s, lambda: changed.is_set() and len(heard) >= 2 or any(m.get("status") == "fail" for m in s.pushed))
                self.until(s, lambda: s.standing and "1 waiting" in s.standing.line)
                time.sleep(.08)
                self.assertEqual(heard, ["working", "needs_you"])
                # A speculative prompt for the prefix may have started
                # before Head supplied the complete request. Never replay it.
                self.assertIn(len(s.terppilot.brain.prompts), (4, 5) if prefix else (4,))
                self.assertFalse(w.did)
                s.stop()
                self.assertFalse(s.standing)

    def test_watch_snapshot_is_private_and_tied_to_one_connection(self):
        s = self.begin(Stage(), lambda t: "look wait\n")
        step = horizon.SessionRead(do="agent", act="status")
        row = dict(app="codex", id="one", state="working", updated=1, title="never include this in the receipt")
        got = [dict(app="codex", ok=True, rows=[row, dict(row, id="closed", status="closed")])]
        step.observe(got)
        row["state"] = "needs_you"
        self.assertEqual(step.seen, {"codex": frozenset({("one", "working", None)})})
        self.assertEqual(json.loads(json.dumps(step)), dict(do="agent", act="status"))
        part = Fake(known=got, fresh=time.time())
        s.terppilot.steps = []
        s.terppilot.first_sessions = part, step.seen
        s.host.addons["agents"] = Fake(known=got, fresh=time.time())
        with self.assertRaises(LookupError):
            horizon.Watch(s.epoch, SESSIONS, "sessions", s)
        s.host.addons["agents"] = part
        part.private = lambda n: True
        with self.assertRaises(LookupError):
            horizon.Watch(s.epoch, SESSIONS, "sessions", s)

    def test_spoken_watch_stays_local_until_his_words_are_final(self):
        goal = "Watch my sessions until I say stop"
        for prefix in ("", "Watch my sessions", goal):
            with self.subTest(prefix=prefix):
                w = Stage()
                def offline(_):
                    raise ConnectionError("no planner")
                s = self.begin(w, offline)
                s.host.addons["agents"] = Fake(known=[dict(app="codex", ok=True, rows=[
                    dict(app="codex", id="one", state="working", updated=1)])], fresh=time.time())
                s.desktop.current = lambda: self.fail("a session watch cannot read my current window")
                head = app.Head(prefix)
                self.assertTrue(head.over(goal))
                s.jobs.put((s.epoch, prefix, [], head))
                self.until(s, lambda: s.standing or any(m.get("status") in ("error", "fail") for m in s.pushed))
                self.assertEqual(s.terppilot.brain.prompts, [])
                self.assertEqual(s.standing.goal, goal)
                self.assertFalse(w.did)
                s.stop()

    def test_spoken_watch_waits_for_a_correction_before_planning(self):
        for final in (None, SESSIONS):
            with self.subTest(final=final):
                goal, waiting, w = "Watch my sessions until I say stop", threading.Event(), Stage()
                s = self.begin(w, lambda _: "look wait\n")
                s.host.addons["agents"] = Fake(known=[dict(app="codex", ok=True, rows=[])], fresh=time.time())
                head = app.Head(goal)
                original = s.all_said
                def watch(*args):
                    waiting.set()
                    return original(*args)
                s.all_said = watch
                s.jobs.put((s.epoch, goal, [], head))
                self.assertTrue(waiting.wait(2))
                self.assertTrue(head.over(final))
                self.until(s, lambda: s.standing if final else s.active is None)
                if final:
                    self.assertEqual(s.standing.goal, final)
                    self.assertEqual(len(s.terppilot.brain.prompts), 1)
                    self.assertIn(final, s.terppilot.brain.prompts[0])
                else:
                    self.assertFalse(s.standing or s.terppilot.brain.prompts)
                self.assertFalse(w.did)
                s.stop()

    def project_agents(self, goal):
        import agents
        from agent_connect.hub import Hub

        # Codex puts the working directory in extra. The title alone points
        # at the wrong conversation.
        target = dict(app="codex", id="build", title="Compiler fix", status="active",
                      state="working", updated=1, extra=r"C:\work\Atlas")
        other = dict(target, id="invoice", title="Atlas", extra=r"C:\work\Billing")
        rows = [target, other]
        adapter = Fake(list=lambda limit: [dict(r) for r in rows], read=Mock(return_value=[]),
                       send=Mock(), close=lambda: None)
        host = Fake(addons={}, said=goal, order=goal, push=Mock())
        with patch.object(agents.parts, "stays", return_value=True):
            part = agents.Agents(host, Hub(dict(codex=adapter)))
        self.addCleanup(part.close)
        part.private = lambda *args: False
        part.session_rules = lambda: ()
        host.addons["agents"] = part
        return Fake(part=part, rows=rows, target=target, other=other, adapter=adapter)

    def test_stop_everything_retires_a_background_briefing_but_plain_stop_spares_it(self):
        for route, words in (("stop", "Stop"), ("stop", "Stop everything"), ("stop", "Cancel all"),
                             ("called_off", "Stop"), ("called_off", "Stop everything"),
                             ("settled", "Stop"), ("settled", "Stop everything")):
            with self.subTest(route=route, words=words):
                all_work = words != "Stop"
                s = self.begin(Stage(), lambda _: "look wait\n")
                x = self.project_agents("Brief Atlas on Compiler fix")
                s.host.addons["agents"] = x.part
                writing, resume, worker = threading.Event(), threading.Event(), []

                def pack(*args):
                    worker.append(threading.current_thread())
                    writing.set()
                    if not resume.wait(4):
                        raise AssertionError("briefing was never released")
                    return "Review this change", None

                x.part.host.know, x.part.host.say, x.part.host.log = Mock(), Mock(), Mock()
                x.part.host.approve = Mock(return_value=False)
                x.part.pack = pack
                turn = x.part.turn
                x.part.serve({"act": "brief", "from": "Compiler fix", "to": "Atlas"})
                try:
                    self.assertTrue(writing.wait(4))
                    self.assertEqual(app.words.stops_all(words), all_work)
                    if route == "stop":
                        s.stop(everybody=app.words.stops_all(words))
                    else:
                        del s.called_off  # restore the real listener on this otherwise idle session
                        self.assertFalse(s.active or s.pending or s.standing or not s.jobs.empty())
                        self.assertTrue(x.part.writing)
                        began, epoch = time.perf_counter() - .1, s.epoch
                        first, second = (s.called_off, s.settled) if route == "called_off" else (s.settled, s.called_off)
                        first(words, began)
                        self.assertEqual(x.part.turn, turn + int(all_work))
                        self.assertEqual(s.epoch, epoch + int(all_work))
                        # The other listener can still report the very same Stop.
                        second(words, began)
                        self.assertEqual(x.part.turn, turn + int(all_work))
                        self.assertEqual(s.epoch, epoch + int(all_work))
                finally:
                    resume.set()
                    for job in worker:
                        job.join(4)
                self.assertFalse(x.part.writing)
                self.assertEqual(x.part.turn != turn, all_work)
                self.assertEqual(x.part.host.approve.call_count, int(not all_work))
                self.assertEqual(x.part.host.know.call_count, int(not all_work))
                x.adapter.send.assert_not_called()

    def test_project_watch_matches_only_one_explicit_destination(self):
        for name, app_id, phrase in (("Atlas", "t3", "Manage my T3 Code chats for project Atlas"),
                                     ("Fix A-B", "t3", 'Watch all my T3 threads for project "Fix A-B"'),
                                     ("Atlas One", "claude", "Monitor my Claude sessions in the Atlas One project"),
                                     ("red and blue", "codex", "Watch my Codex sessions for project 'red and blue'")):
            goal = phrase + " until I say stop"
            self.assertTrue(horizon.status_only(phrase, starting=True))
            self.assertEqual(horizon.watching(goal), "sessions")
            scope = horizon.project_scope(goal)
            self.assertEqual((scope.name, scope.app, scope.manage), (name, app_id, phrase.startswith("Manage")))
        for text in ('"Project Atlas"', '"Project Atlas" and "Project Billing"', 'project Atlas and project Billing',
                     'project Atlas then close Mail', 'two projects', 'project', 'workspace "Atlas"'):
            self.assertFalse(horizon.project_scope("Watch my sessions for " + text + " until I say stop").name)
        self.assertIsNone(horizon.project_scope(SESSIONS))
        self.assertFalse(horizon.watching("Type ‘Manage my sessions for project A until I say stop’"))

    def test_project_session_modifiers_do_not_broaden_the_watch(self):
        for phrase, app_id, manage in (
                ("Handle all of my Atlas sessions", None, True),
                ("Manage all of my sessions in project Atlas", None, True),
                ("Watch my Codex sessions in Atlas", "codex", False),
                ("I want you to handle all of my Atlas sessions", None, True),
                ("Run all of my Codex sessions for Atlas", "codex", True),
                ("Manage my sessions on Atlas", None, True),
                ("Watch all of my Claude Code Atlas sessions", "claude", False),
                ("Please manage my T3 Code Atlas threads", "t3", True)):
            with self.subTest(phrase=phrase):
                goal = phrase + " while I am gone"
                self.assertTrue(horizon.status_only(phrase, starting=True))
                self.assertEqual(horizon.watching(goal), "sessions")
                scope = horizon.project_scope(goal)
                self.assertEqual((scope.name, scope.app, scope.manage), ("Atlas", app_id, manage))

        for phrase in ("Handle all in project Atlas", "Manage my Atlas and Billing sessions",
                       "Handle my Atlas sessions and manage Billing", "Handle my Atlas sessions in project Billing"):
            with self.subTest(phrase=phrase):
                goal = phrase + " while I am gone"
                self.assertEqual(horizon.watching(goal), "sessions")
                self.assertFalse(horizon.project_scope(goal).name)
                self.assertTrue(horizon.remit("sessions", goal, dict(do="agent", act="send")))

        for phrase in ("Handle all sessions", "Handle all of my sessions", "Watch my Codex sessions",
                       "Watch my T3 Code threads", "Handle my active sessions", "Watch my sessions for a reply",
                       "Monitor my sessions in the background"):
            with self.subTest(phrase=phrase):
                goal = phrase + " while I am gone"
                self.assertEqual(horizon.watching(goal), "sessions")
                self.assertIsNone(horizon.project_scope(goal))
        self.assertTrue(horizon.status_only("Watch all of my sessions while I am gone"))
        for phrase in ("Handle all tickets in project Atlas", "Watch this window in project Atlas", "Watch Slack chats"):
            self.assertEqual(horizon.watching(phrase + " while I am gone"), "window")
        self.assertFalse(horizon.watching("Handle all in project Atlas"))
        self.assertFalse(horizon.watching("Type 'Handle all of my Atlas sessions while I am gone'"))

    def test_provider_watch_distinguishes_sessions_from_the_app_window(self):
        for app in ("OMP", "Tern", "Codex", "Claude Code", "T3 Code", "Antigravity"):
            with self.subTest(app=app):
                phrase = f"Watch my {app} sessions"
                self.assertTrue(horizon.status_only(phrase, starting=True))
                self.assertFalse(horizon.watching(phrase))
                goal = phrase + " until I say stop"
                self.assertEqual(horizon.watching(goal), "sessions")
                self.assertIsNone(horizon.project_scope(goal))
                self.assertFalse(horizon.status_only(goal))
                self.assertFalse(horizon.watching(f'Type "{goal}"'))
                self.assertIsNone(horizon.project_scope(f"Monitor my active {app} sessions while I'm gone"))
                window = f"Watch the {app} window until I say stop"
                self.assertFalse(horizon.status_only(window, starting=True))
                self.assertEqual(horizon.watching(window), "window")
                self.assertTrue(horizon.observing("window", window))
                self.assertTrue(horizon.remit("window", window, dict(do="agent", act="status")))

    def test_provider_names_can_still_name_a_project(self):
        for app in ("OMP", "Tern"):
            for phrase, name, provider in (
                    (f"Watch my sessions for project {app}", app, None),
                    (f"Watch my Codex sessions in {app}", app, "codex"),
                    (f"Watch my Codex {app} sessions", app, "codex"),
                    (f"Watch my {app} threads for project Atlas", "Atlas", app.lower())):
                with self.subTest(phrase=phrase):
                    goal = phrase + " until I say stop"
                    self.assertEqual(horizon.watching(goal), "sessions")
                    scope = horizon.project_scope(goal)
                    self.assertEqual((scope.name, scope.app, scope.manage), (name, provider, False))

    def test_project_watch_polite_speech_keeps_the_verb_and_exact_name(self):
        send = dict(do="agent", act="send", to="Build", text="Continue.")
        for phrase, name, app_id, manage in (
                ("hey TerpPilot can you watch my uh Codex sessions for project atlas", "atlas", "codex", False),
                ("hey TerpPilot can you manage my uh sessions for project atlas", "atlas", None, True),
                ("TerpPilot, manage my Claude, um, chats for project Please", "Please", "claude", True),
                ('Could you please watch all my T3 Code threads for project "Uh Please"', "Uh Please", "t3", False),
                ("Watch my Codex sessions for project Please Manage", "Please Manage", "codex", False)):
            goal = phrase + " until I say stop please"
            with self.subTest(goal=goal):
                self.assertTrue(horizon.status_only(phrase, starting=True))
                self.assertEqual(horizon.watching(goal), "sessions")
                scope = horizon.project_scope(goal)
                self.assertEqual((scope.name, scope.app, scope.manage), (name, app_id, manage))
                self.assertEqual(not horizon.remit("sessions", goal, send), manage)
        start = "Hey TerpPilot, can you watch my, uh, Codex sessions for project "
        for rest in ("until I say stop please", "Atlas and Billing until I say stop please",
                     "Atlas until I say stop please then manage Billing", "Atlas until I say stop, please close Mail"):
            with self.subTest(rest=rest):
                self.assertFalse(horizon.project_scope(start + rest).name)
                self.assertTrue(horizon.remit("sessions", start + rest, send))

    def test_project_folder_on_an_incomplete_list(self):
        from agent_connect.core import ThreadList
        goal = 'Watch my Codex sessions for project "C:/work/Atlas" until I say stop'
        self.assertEqual(horizon.watching(goal), "sessions")
        x = self.project_agents(goal)
        x.rows.append(dict(x.target, id="another", extra=r"D:\folder\work\Atlas", state="needs_you"))
        x.adapter.list = lambda limit: ThreadList([dict(r) for r in x.rows], limit, partial=True)
        scope = horizon.project_scope(goal)
        self.assertFalse(scope.manage)
        list_ = scope.read(x.part)
        self.assertTrue(list_[0]["partial"])
        self.assertEqual([r["id"] for r in list_[0]["rows"]], ["build"])
        x.target.update(extra=r"C:\work\Atlas\subdir")
        self.assertEqual(scope.read(x.part)[0]["rows"], [])
        for request in (goal.replace('"C:/work/Atlas"', "Atlas"), goal.replace("Watch", "Manage"),
                        goal.replace("Codex ", ""), goal.replace("/work/", "/work/../work/"),
                        goal.replace("work", "my  work"), goal.replace("C:/", "//server/")):
            with self.subTest(request=request), self.assertRaises(horizon.ProjectChanged):
                horizon.project_scope(request).read(x.part)
        x.adapter.read.assert_not_called()
        x.adapter.send.assert_not_called()

    def test_project_watch_rejects_duplicate_ids_across_roots(self):
        goal = "Watch my Codex sessions for project Atlas while I'm away"
        x = self.project_agents(goal)
        x.other["id"] = x.target["id"]
        with self.assertRaises(horizon.ProjectChanged):
            horizon.project_scope(goal).read(x.part)
        x.adapter.read.assert_not_called()
        x.adapter.send.assert_not_called()

    def test_project_watch_wakes_only_for_the_verified_directory(self):
        clock = Fake(now=0.)
        self.enterContext(patch.object(horizon, "time", Fake(monotonic=lambda: clock.now, time=lambda: 1000 + clock.now)))
        for goal in ("Watch all my sessions for project Atlas until I say stop",
                     "Manage all my sessions for project Atlas until I say stop",
                     "Handle all of my Atlas sessions while I am gone"):
            with self.subTest(goal=goal):
                x = self.project_agents(goal)
                s = Fake(host=x.part.host, epoch=1, terppilot=Fake(steps=[], written=[]),
                         pending=False, dictation=Fake(on=False), push=Mock())
                s.standing = w = horizon.Watch(1, goal, "sessions", s)
                self.assertEqual(w.local_alerts, goal.startswith("Watch"))
                self.assertEqual(w.last, {"codex": {("build", "working", None)}})

                def poll():
                    clock.now += 10
                    s.jobs = Fake(get=Mock(side_effect=[queue.Empty, None]), empty=lambda: True)
                    return w.next_job(s)

                if goal.startswith("Handle"):
                    with patch.object(x.adapter, "list", side_effect=TimeoutError):
                        self.assertIsNone(poll())
                    self.assertIn("reconnect", w.line.lower())

                x.other.update(state="needs_you", updated=2)
                self.assertIsNone(poll())
                self.assertEqual(w.last, {"codex": {("build", "working", None)}})
                self.assertFalse(w.error or w.announcement)
                x.target.update(state="needs_you", updated=3)
                self.assertEqual(poll(), (1, goal, [], w))
                self.assertEqual(w.last, {"codex": {("build", "needs_you", 3)}})
                if goal.startswith("Watch"):
                    self.assertIn("needs you", w.announcement)
                else:
                    self.assertEqual(w.due, {"codex"})
                x.adapter.read.assert_not_called()
                x.adapter.send.assert_not_called()

    def test_project_management_rechecks_local_questions_on_complete_coverage(self):
        goal = "Manage my sessions for project Atlas until I say stop"
        for case in ("unchanged", "replaced", "resolved", "gone", "moved", "stop", "other watch", "reconnected", "second app"):
            with self.subTest(case=case):
                target = dict(app="codex", id="build", state="working", updated=1, extra="C:/work/Atlas")
                other = dict(target, id="invoice", state="needs_you", title="Atlas", extra="C:/work/Billing")
                codex = dict(app="codex", ok=True, rows=[target, other])
                claude = dict(app="claude", ok=True, rows=[])
                part = Fake(hub=Fake(apps=["codex", "claude"]), missing_lists=lambda got: False,
                            look=lambda **options: [codex, claude])
                p = Fake(steps=[], written=[])
                s = Fake(host=Fake(addons={"agents": part}), terppilot=p, epoch=1, pending=False,
                         dictation=Fake(on=False), push=Mock())

                def poll():
                    w = s.standing
                    w.poll_at = 0
                    s.jobs = Fake(get=Mock(side_effect=[queue.Empty, None]), empty=lambda: True)
                    return w.next_job(s)

                s.standing = first = horizon.Watch(1, goal, "sessions", s)
                codex["partial"] = True
                target.update(state="needs_you", updated=2)
                self.assertEqual(poll(), (1, goal, [], first))
                self.assertTrue(first.partial_notice)
                self.assertEqual(first.announcement, "One session needs you. I could only check some sessions.")
                p.session_portions, p.session_incomplete = first.portions, first.incomplete
                s.standing = w = horizon.Watch(1, goal, "sessions", s, first)
                self.assertIsNone(poll())
                codex["partial"] = False
                if case == "replaced":
                    target.update(updated=3)
                if case == "resolved":
                    target.update(state="working")
                if case == "gone":
                    codex["rows"].remove(target)
                if case == "moved":
                    target.update(extra="C:/work/Billing")
                if case in ("stop", "other watch", "reconnected"):
                    def interrupt(**options):
                        if case == "stop":
                            s.epoch += 1
                        elif case == "reconnected":
                            part.hub = Fake(apps=["codex", "claude"])
                        else:
                            s.standing = object()
                        return [codex, claude]
                    part.look = interrupt
                if case == "second app":
                    claude["partial"] = True
                    self.assertIsNone(poll())
                    claude["partial"] = False
                if case in ("unchanged", "replaced", "second app"):
                    self.assertEqual(poll(), (1, goal, [], w))
                    self.assertFalse(w.partial_notice or w.announcement)
                    self.assertEqual(w.due, {"codex"})
                    self.assertEqual(w.alerts, {("codex", ("build", target["updated"]))})
                    p.session_portions, p.session_incomplete = {}, set()
                    s.standing = horizon.Watch(1, goal, "sessions", s, w)
                    self.assertIsNone(poll())
                elif case == "reconnected":
                    self.assertEqual(poll(), (1, goal, [], w))
                    self.assertTrue(w.error)
                    self.assertFalse(w.due or w.alerts)
                else:
                    self.assertIsNone(poll())
                    self.assertFalse(w.due or w.alerts)
                self.assertNotIn("invoice", str(w.last))
                self.assertNotIn("Billing", str(s.push.mock_calls))

    def test_project_management_rechecks_after_another_app_recovers(self):
        from agent_connect.core import ConnectError, ThreadList
        goal = "Manage all my sessions for project Atlas while I'm gone"
        for case in ("offline", "partial", "complete", "already acted"):
            with self.subTest(case=case):
                x = self.project_agents(goal)
                idle = dict(app="claude", id="quiet", state="idle", updated=1, title="Compile",
                            status="idle", extra=x.target["extra"])
                healthy = lambda limit: [dict(idle)]
                sibling = x.part.hub.apps["claude"] = Fake(list=healthy, close=lambda: None)
                p = x.part.host.terppilot = Fake(steps=[], written=lambda step: "status",
                                                session_scope=horizon.project_scope(goal))
                s = Fake(host=x.part.host, epoch=1, terppilot=p, pending=False, dictation=Fake(on=False), push=Mock())

                def poll():
                    s.standing.poll_at = 0
                    s.jobs = Fake(get=Mock(side_effect=[queue.Empty, None]), empty=lambda: True)
                    return s.standing.next_job(s)

                s.standing = first = horizon.Watch(1, goal, "sessions", s)
                self.assertIsNone(poll())
                x.target.update(state="needs_you", _request=(("waitingOnUserInput", "question"),))
                if case == "partial":
                    sibling.list = lambda limit: ThreadList(healthy(limit), limit, partial=True)
                self.assertEqual(poll(), (1, goal, [], first))
                # Claude can also drop between the wake and the planner's
                # status. Codex itself is still readable, but no target in
                # this project can be verified until both reads succeed.
                if case in ("offline", "already acted"):
                    sibling.list = Mock(side_effect=ConnectError("claude: could not read its index"))
                read = horizon.SessionRead(do="agent", act="status", scope=first.scope)
                x.part.serve(read)
                self.assertIn("codex", read.seen)
                self.assertEqual(bool(first.scope.listed), case == "complete")
                p.steps = [dict(read)]
                p.first_sessions = x.part, read.seen
                p.session_reads = p.session_live = set(read.seen)
                p.session_incomplete, p.session_portions = read.incomplete, read.portions
                p.session_action = case == "already acted"
                s.standing = w = horizon.Watch(1, goal, "sessions", s, first)
                self.assertIsNone(poll())
                sibling.list = healthy
                if case in ("offline", "partial"):
                    self.assertEqual(poll(), (1, goal, [], w))
                    self.assertFalse(w.partial_notice or w.incomplete)
                    self.assertEqual(w.due, {"codex"})
                self.assertIsNone(poll())
                x.adapter.read.assert_not_called()
                x.adapter.send.assert_not_called()

    def test_partial_project_notice_precedes_one_planner_pass(self):
        from agent_connect.core import ThreadList
        goal = "Manage my Codex sessions for project Atlas until I say stop"
        x = self.project_agents(goal)
        partial = False
        x.adapter.list = lambda limit: ThreadList([dict(row) for row in x.rows], limit, partial=partial)
        p, desktop = planner(Stage(), lambda _: "look wait\n")
        p.host = Fake(addons={"agents": x.part}, owner=lambda do: x.part if do == "agent" else None)
        s = Fake(host=p.host, epoch=1, terppilot=p, pending=False, dictation=Fake(on=False), push=Mock())
        self.assertEqual(p.run(goal, None, pilot.LOCAL_TURNS, desktop)["calls"], 0)
        s.standing = horizon.Watch(1, goal, "sessions", s)
        x.target.update(state="needs_you", _request=(("waitingOnUserInput", "turn"),))
        x.other.update(state="needs_you", title="Unrelated invoice")
        for partial, calls in [(True, 0), (False, 1), (False, None)]:
            w = s.standing
            w.poll_at = 0
            s.jobs = Fake(get=Mock(side_effect=[queue.Empty, None]), empty=lambda: True)
            job = w.next_job(s)
            if calls is None:
                self.assertIsNone(job)
                continue
            self.assertEqual(job, (1, goal, [], w))
            self.assertEqual(w.partial_notice, partial)
            result = p.run(goal, None, pilot.LOCAL_TURNS, desktop, returning=w)
            self.assertEqual((result["status"], result["calls"]), ("waiting", calls))
            self.assertEqual("needs you" in result["say"], partial)
            s.standing = horizon.Watch(1, goal, "sessions", s, w)
        self.assertEqual(len(p.brain.prompts), 1)
        self.assertNotIn("Unrelated invoice", str(p.brain.prompts))
        x.adapter.read.assert_not_called()
        x.adapter.send.assert_not_called()

    def test_quiet_project_management_waits_on_the_original_read(self):
        goal = "Manage all my sessions for project Atlas until I say stop"
        x = self.project_agents(goal)
        x.other.update(state="needs_you")
        x.adapter.list = Mock(wraps=x.adapter.list)
        p, desktop = planner(Stage(), lambda _: "look wait\n")
        p.host = Fake(addons={"agents": x.part}, owner=lambda do: x.part if do == "agent" else None)
        result = p.run(goal, None, pilot.LOCAL_TURNS, desktop)
        self.assertEqual(result["status"], "waiting")
        self.assertEqual(result["calls"], 0)
        self.assertFalse(p.brain.prompts)
        self.assertEqual(p.first_sessions, (x.part, {"codex": {("build", "working", None)}}))

        # A question can arrive between the initial read and Watch starting.
        # It must not disappear into a second baseline, or fire twice.
        x.target.update(state="needs_you", updated=2)
        s = Fake(host=p.host, epoch=1, terppilot=p, pending=False, dictation=Fake(on=False), push=Mock())
        s.standing = w = horizon.Watch(1, goal, "sessions", s)
        self.assertTrue(w.managing and not w.local_alerts)
        self.assertEqual(x.adapter.list.call_count, 1)
        for expected in ((1, goal, [], w), None):
            w.poll_at = 0
            s.jobs = Fake(get=Mock(side_effect=[queue.Empty, None]), empty=lambda: True)
            self.assertEqual(w.next_job(s), expected)
        self.assertEqual(w.last, {"codex": {("build", "needs_you", 2)}})
        x.adapter.read.assert_not_called()
        x.adapter.send.assert_not_called()

    def test_project_management_stop_or_replaced_connection_during_first_read(self):
        goal = "Manage my Codex sessions for project Atlas until I say stop"
        for reason in ("stop", "changed", "reconnected"):
            with self.subTest(reason=reason):
                x = self.project_agents(goal)
                p, desktop = planner(Stage(), lambda _: "look wait\n")
                p.host = Fake(addons={"agents": x.part}, owner=lambda do: x.part if do == "agent" else None)
                real = x.adapter.list
                def changed(limit):
                    if reason == "stop":
                        p.halted = True
                    elif reason == "reconnected":
                        x.part.hub = Fake()
                    else:
                        p.host.addons.pop("agents", None)
                    return real(limit)
                x.adapter.list = changed
                with patch.object(x.part, "hub", x.part.hub):
                    result = p.run(goal, None, pilot.LOCAL_TURNS, desktop)
                self.assertEqual(result["status"], "stopped" if reason == "stop" else "fail")
                self.assertFalse(p.brain.prompts or p.first_sessions)
                x.adapter.send.assert_not_called()

    def project_call(self, verb, blocked=None):
        goal = verb + " all my sessions for project Atlas until I say stop"
        x = self.project_agents(goal)
        x.target.update(state="needs_you", _request=(("waitingOnUserInput", "turn"),))
        x.other.update(state="needs_you", updated=2)
        if blocked == "private":
            x.part.private = lambda app, title="": title == x.target["title"]
        if blocked == "ambiguous":
            x.rows.append(dict(x.target, id="second", title="Unrelated draft", extra=r"D:\folder\other\Atlas"))
        answer = dict(conv=x.other, text="Unheard invoice total", pos=0, heard=False)
        x.part.answers["codex", "invoice"] = answer

        def plan(text):
            if len(s.terppilot.brain.prompts) > 1:
                return "look wait\n"
            return [dict(do="agent", act="status"), dict(do="look")]

        w = Stage()
        s = self.begin(w, plan)
        # The existing planner remembers the last conversation independently
        # of Pilot's prompt. Watching stays local. Management needs a fresh one.
        previous = s.terppilot.brain
        s.terppilot.sent = 400
        def renew():
            s.terppilot.brain = Script(plan)
            s.terppilot.sent = 0
            return True
        s.terppilot.renew = Mock(side_effect=renew)
        s.host.addons["agents"] = x.part
        s.host.owner = lambda do: x.part if do == "agent" else None
        s.host.said = s.host.order = goal
        s.host.push = Mock()
        x.part.host = s.terppilot.host = s.host
        s.desktop.current = w.read = w.see = screen = Mock(side_effect=AssertionError("read the screen"))
        s.written(goal)
        self.until(s, lambda: any(m.get("status") for m in s.pushed))
        result = next(m for m in s.pushed if m.get("status"))
        prompts = s.terppilot.brain.prompts
        self.assertFalse(previous.prompts)
        self.assertEqual(s.terppilot.renew.call_count, int(verb == "Manage"))
        screen.assert_not_called()
        self.assertFalse(w.did)
        x.adapter.read.assert_not_called()
        x.adapter.send.assert_not_called()
        self.assertFalse(answer["heard"])
        for secret in ("Unheard invoice total", "Billing", "Unrelated draft"):
            self.assertNotIn(secret, str((prompts, result)))
        if verb == "Watch":
            self.assertEqual(prompts, [])
        if blocked:
            self.assertIsNone(s.standing)
            self.assertIn(result["status"], ("ask", "fail"), result)
            self.assertNotIn("Compiler fix", str((prompts, result)))
            return
        self.assertEqual(result["status"], "watching", result)
        self.assertEqual(s.standing.last, {"codex": {("build", "needs_you", x.target["_request"])}})
        if verb == "Manage":
            self.assertEqual(s.terppilot.first_sessions, (x.part, s.standing.last))
            self.assertEqual(len(prompts), 2)
            self.assertIn("Compiler fix", prompts[-1])
            self.assertNotIn("Two are waiting", prompts[-1])
        s.written("stop")
        self.assertFalse(s.standing)

    def test_project_conversation_does_not_cross_a_failed_restart(self):
        p, desk = planner(Stage(), lambda t: "answer unrelated\n")
        previous = p.brain
        p.sent = 20
        p.renew = Mock(return_value=False)
        outcome = p.run("Manage my sessions for project Atlas until I say stop", None, pilot.LOCAL_TURNS, desk)
        self.assertIn(outcome["status"], ("ask", "fail"))
        self.assertFalse(previous.prompts)
        p.renew.assert_called_once()
        # A later ordinary question must also start outside a previous project.
        p.project_context = object()
        outcome = p.run("Explain the weather forecast", None, pilot.LOCAL_TURNS, desk)
        self.assertIn(outcome["status"], ("ask", "fail"))
        self.assertFalse(previous.prompts)
        self.assertEqual(p.renew.call_count, 2)

    def test_project_watch_stays_local(self):
        self.project_call("Watch")

    def test_project_management_filters_status_and_observation(self):
        self.project_call("Manage")

    def test_project_watch_cannot_fall_back_to_every_session(self):
        for verb in ("Watch", "Manage"):
            for blocked in ("private", "ambiguous"):
                with self.subTest(verb=verb, blocked=blocked):
                    self.project_call(verb, blocked)

    def test_project_spoken_handoff_keeps_the_exact_final_name(self):
        s = app.Session.__new__(app.Session)
        s.lane, s.asked, s.piece, s.going = threading.RLock(), (0., 0.), ("", 0.), None
        s.sure_of, s.meant, s.settle_claim, s.claim = lambda: False, lambda text: text, lambda: None, None
        def handoff(first, final):
            s.head = head = app.Head(first)
            s.goes(final, [], None, known=True)
            self.assertIs(s.going, head)
            self.assertTrue(head.known and not head.waits)
            return head.text
        for before, after in (('project "A-B"', 'project "AB"'), ("project Atlas Pro", "project Atlas"),
                              ("project Atlas", "project AtlasX"), ('"Project Atlas"', 'project "Atlas"')):
            with self.subTest(before=before, after=after):
                first, final = [f"Watch all my sessions for {name} until I say stop" for name in (before, after)]
                self.assertEqual(handoff(first, final), final)
                s.got_for, s.raw, s.got = (first, 0), final, app.words.clean(final)
                self.assertEqual(s.second(first), final)
        # Ordinary speech can still use the better spelling from the first listener.
        self.assertEqual(handoff("Play lo-fi music", "Play lofi music"), "Play lo-fi music")

    def test_project_spoken_watch_waits_for_the_whole_target(self):
        prefix = "Watch all my sessions"
        all_sessions = prefix + " until I say stop"
        atlas = prefix + " for project Atlas until I say stop"
        billing = "Watch my Codex sessions for project Billing until I say stop"
        for first, final, expected in ((prefix, atlas, "build"), (all_sessions, atlas, "build"),
                                       ("Manage my T3 Code threads for project Atlas until I say stop", billing, "invoice"),
                                       (atlas, all_sessions, None), (atlas, prefix + " for project", None)):
            with self.subTest(first=first, final=final):
                x = self.project_agents(final)
                x.adapter.list = Mock(wraps=x.adapter.list)
                s = self.begin(Stage(), lambda _: "look wait\n")
                s.host.addons["agents"] = x.part
                s.host.approve = s.terppilot.approve = Mock(return_value=False)
                s.desktop.current = Mock(side_effect=AssertionError("looked at the screen"))
                s.head = head = app.Head(first)
                self.addCleanup(head.over, None)
                waiting, original = threading.Event(), s.all_said
                def hear(*args):
                    waiting.set()
                    return original(*args)
                s.all_said = hear
                s.jobs.put((s.epoch, first, [], head))
                self.assertTrue(waiting.wait(2))
                self.assertFalse(s.standing or s.terppilot.brain.prompts)
                x.adapter.list.assert_not_called()
                s.goes(final, [], None, known=True)
                self.until(s, lambda: any(m.get("status") for m in s.pushed))
                if expected:
                    self.assertEqual(s.standing.goal, final)
                    self.assertEqual(s.standing.last, {"codex": {(expected, "working", None)}})
                    s.stop()
                else:
                    self.assertIsNone(s.standing)
                    self.assertTrue(any(m.get("status") == "ask" for m in s.pushed))
                    x.adapter.list.assert_not_called()
                self.assertEqual(s.terppilot.brain.prompts, [])
                s.desktop.current.assert_not_called()
                s.host.approve.assert_not_called()
                x.adapter.read.assert_not_called()
                x.adapter.send.assert_not_called()

    def test_project_qualifier_after_a_pause_precedes_the_first_prompt(self):
        prefix = "Watch all my sessions"
        rest = "for project Atlas until I say stop"
        x = self.project_agents(prefix + " " + rest)
        s = self.begin(Stage(), lambda _: "look wait\n")
        s.host.addons["agents"] = x.part
        s.desktop.current = Mock(side_effect=AssertionError("looked at the screen"))
        s.going = head = app.Head(prefix)
        self.assertTrue(head.over(prefix))
        head.added = rest
        s.jobs.put((s.epoch, prefix, [], head))
        self.until(s, lambda: any(m.get("status") for m in s.pushed))
        self.assertEqual(s.standing.goal, prefix + " " + rest)
        self.assertEqual(s.standing.last, {"codex": {("build", "working", None)}})
        self.assertEqual(s.terppilot.brain.prompts, [])
        s.desktop.current.assert_not_called()
        s.stop()

    def test_passive_watch_reports_changes_without_a_planner(self):
        w = Stage()
        def disconnected(_):
            raise ConnectionError("no planner")
        s = self.begin(w, disconnected)
        rows = [dict(app=n, id="same", state="working", title="PRIVATE TITLE", updated=1) for n in ("codex", "claude")]
        part = Fake(known=[dict(app=row["app"], ok=True, rows=[row]) for row in rows], fresh=time.time())
        s.host.addons["agents"] = part
        s.desktop.current = lambda: self.fail("a watch does not need the current window")
        s.written("Watch my sessions until I tell you to stop.")
        self.until(s, lambda: s.standing)
        self.assertEqual(s.terppilot.brain.prompts, [])
        def reports():
            return [m["text"] for m in s.pushed if m.get("status") == "watching"]
        self.assertEqual(len(reports()), 1)
        rows[0].update(state="needs_you", updated=2)
        self.until(s, lambda: len(reports()) == 2)
        self.assertIn("needs you", reports()[-1])
        rows[0]["updated"] = 3   # a second question in the same conversation
        self.until(s, lambda: len(reports()) == 3)
        rows[1]["state"] = "done"
        self.until(s, lambda: len(reports()) == 4)
        self.assertIn("finished", reports()[-1])
        part.known.reverse()
        rows[1]["updated"] = 4
        time.sleep(.08)
        self.assertEqual(len(reports()), 4)
        self.assertNotIn("PRIVATE TITLE", str(s.pushed))
        self.assertFalse(s.terppilot.brain.prompts or w.did)
        s.written("stop")
        self.assertFalse(s.standing)
        rows[0]["updated"] = 5
        time.sleep(.06)
        self.assertEqual(len(reports()), 4)
        self.assertFalse(s.terppilot.brain.prompts or w.did)

    def test_partial_alerts_reach_the_owner_once_even_during_management(self):
        for goal in ("Watch my sessions until I say stop", SESSIONS):
            with self.subTest(goal=goal):
                w = Stage()
                s = self.begin(w, lambda text: "look wait\n")
                rows = [dict(app="codex", id=str(i), state="working", title="PRIVATE TITLE", updated=1) for i in range(500)]
                status = dict(app="codex", ok=True, partial=True, rows=rows)
                polls = []
                def look(wait):
                    polls.append(1)
                    return [dict(status, rows=[dict(r) for r in rows])]
                part = Fake(known=[], fresh=0, look=look)
                s.host.addons["agents"] = part
                s.written(goal)
                self.until(s, lambda: s.standing)
                initial = len(s.terppilot.brain.prompts)
                def reports():
                    return [m["text"] for m in s.pushed if m.get("status") == "watching" and "needs you" in m["text"]]
                rows[0].update(state="needs_you", updated=2)
                self.until(s, lambda: reports() and s.standing)
                self.assertIn("only check some", reports()[0])
                status["partial"] = False
                n = len(polls)
                self.until(s, lambda: len(polls) >= n + 3)
                self.assertEqual(len(reports()), 1)
                self.assertEqual(len(s.terppilot.brain.prompts), initial)
                self.assertNotIn("PRIVATE TITLE", str(s.pushed))
                self.assertFalse(w.did)
                s.written("stop")
                self.assertFalse(s.standing)

    def test_passive_watch_is_only_the_unqualified_owner_request(self):
        for goal in ("Watch my sessions until I say stop", "Please monitor all my sessions while I’m gone.",
                     "Keep watching my sessions until I tell you to stop"):
            self.assertTrue(horizon.status_only(goal), goal)
        for goal in (SESSIONS, "Handle all my sessions and run everything while I’m gone",
                     "Watch my sessions until I say stop and check the builds", "Watch my sessions for a reply while I’m gone",
                     "Watch my sessions ‘tests passed’ until I say stop", "Watch my Codex sessions until I say stop",
                     "Watch this window until I say stop", "Don't watch my sessions until I say stop",
                     "Watch my sessions", "Type watch my sessions until I say stop"):
            self.assertFalse(horizon.status_only(goal), goal)

    def test_already_waiting_on_the_first_pass(self):
        for goal, calls in [(SESSIONS, 2), ("Watch my sessions until I say stop", 0),
                            ("Watch my sessions for a reply while I’m gone", 1)]:
            with self.subTest(goal=goal):
                w = Stage()
                s = self.begin(w, lambda t: "look wait\n")
                row = dict(app="codex", id="three", state="needs_you", updated=2)
                s.host.addons["agents"] = Fake(known=[dict(app="codex", ok=True, rows=[row])], fresh=time.time())
                s.jobs.put((s.epoch, goal, [], None))
                self.until(s, lambda: s.standing and len(s.terppilot.brain.prompts) >= calls)
                # No work was requested for an observation-only watch. For
                # management the planner gets one chance to inspect the alert.
                time.sleep(.08)
                self.assertEqual(len(s.terppilot.brain.prompts), calls)
                self.assertFalse(w.did)
                s.stop()

    def test_watch_uses_the_agent_service(self):
        w = Stage()
        actions = []
        def plan(text):
            if "came back" in text:
                return "look wait\n"
            return [dict(do="agent", act="status"), dict(do="look")]
        s = self.begin(w, plan)
        row = dict(app="codex", id="three", state="working", updated=0)
        part = Fake(known=[dict(app="codex", ok=True, rows=[row])], fresh=time.time(), DO={"agent"})
        part.serve = lambda step, window: actions.append((step["act"], window)) or "One working"
        s.host.addons["agents"] = part
        s.host.owner = lambda do: part if do == "agent" else None
        s.terppilot.host = s.host
        s.jobs.put((s.epoch, SESSIONS, [], None))
        self.until(s, lambda: s.standing or any(m.get("status") for m in s.pushed))
        self.assertTrue(s.standing, [r for k, r in s.records if k == "result"])
        self.assertEqual(actions, [("status", None)])
        before = s.standing
        row["state"] = "needs_you"
        self.until(s, lambda: s.standing is not before)
        self.assertEqual(actions, [("status", None)] * 2)
        self.assertFalse(w.did)

    def test_agent_watch_means_keep_this_watch(self):
        w, actions = Stage(), []
        def plan(text):
            if "What came back" in text:
                return [dict(do="agent", act="watch", to="Editor"), dict(do="agent", act="send", to="Editor", text="yes")]
            return [dict(do="agent", act="status"), dict(do="look")]
        s = self.begin(w, plan)
        row = dict(app="codex", id="editor", state="needs_you", updated=1)
        part = Fake(known=[dict(app="codex", ok=True, rows=[row])], fresh=time.time(), DO={"agent"})
        part.serve = lambda step, window: actions.append(step["act"]) or "One waiting for you."
        s.host.addons["agents"] = part
        s.host.owner = lambda do: part if do == "agent" else None
        s.terppilot.host = s.host
        s.jobs.put((s.epoch, SESSIONS, [], None))
        self.until(s, lambda: s.standing)
        before = s.standing
        row["updated"] += 1
        self.until(s, lambda: s.standing and s.standing is not before)
        self.assertEqual(actions, ["status", "status"])
        self.assertEqual(len(s.terppilot.brain.prompts), 4)
        self.assertFalse(w.did)

    def test_sessions_reconnect(self):
        w = Stage()
        s = self.begin(w, lambda t: "look wait\n")
        row = dict(app="codex", id="three", state="working", updated=0)
        good = [dict(app="codex", ok=True, rows=[row])]
        part = Fake(known=good, fresh=time.time())
        s.host.addons["agents"] = part
        s.jobs.put((s.epoch, SESSIONS, [], None))
        self.until(s, lambda: s.standing)
        before, polls = s.standing, []
        def outage(wait):
            polls.append(s.standing.delay)
            if len(polls) == 1:
                raise TimeoutError()
            if len(polls) < 5:
                return [dict(app="codex", ok=False, why="it did not answer in time",
                             rows=[dict(row, state="needs_you")])]
            part.fresh = time.time()
            return good
        part.look, part.fresh = outage, 0
        self.until(s, lambda: len(polls) >= 5 and before.delay == 10)
        self.assertEqual(polls, [10, 20, 40, 60, 60])
        self.assertEqual(sum("Reconnecting" in m.get("text", "") for m in s.pushed), 1)
        self.assertIs(before, s.standing)
        self.assertEqual(len(s.terppilot.brain.prompts), 1)
        row["state"] = "needs_you"
        self.until(s, lambda: s.standing is not before)
        self.assertEqual(len(s.terppilot.brain.prompts), 2)
        self.assertFalse(w.did)
        s.host.addons["agents"] = Fake(known=good, fresh=time.time())
        self.until(s, lambda: not s.standing)
        self.assertEqual(len(s.terppilot.brain.prompts), 2)

    def test_one_agent_silent(self):
        row = dict(app="codex", id="three", state="working", updated=0)
        other = dict(app="claude", ok=True, rows=[])
        part = Fake(known=[dict(app="codex", ok=True, rows=[row]), other], fresh=time.time())
        last = horizon.sessions(part)
        part.known[0].update(ok=False, rows=[])
        self.assertEqual(horizon.sessions(part, last), last)
        other["rows"] = [dict(row, app="claude", state="needs_you")]
        self.assertNotEqual(horizon.sessions(part, last), last)
        part.known[0].update(why="permission denied")
        with self.assertRaises(LookupError):
            horizon.sessions(part, last)
        part.private = lambda n: n == "codex"
        with self.assertRaises(LookupError):
            horizon.sessions(part, last)

    def test_one_session_drops_during_the_resumed_read(self):
        import agents
        for act in ("status", "waiting"):
            with self.subTest(act=act):
                w, heard = Stage(), []
                a = dict(app="codex", id="local", title="Editor", state="working", updated=1)
                b = dict(app="claude", id="local", title="Tests", state="working", updated=1)
                def results(online=True):
                    return [dict(app="codex", ok=True, rows=[dict(a)]),
                            dict(app="claude", ok=online, why="" if online else "not open", rows=[dict(b)] if online else [])]
                def request(**kw):
                    # On the resumed pass the alert's app drops between
                    # detection by the watch and the planner's own read.
                    return results(online=len(heard) not in (1, 2))
                part = agents.Agents.__new__(agents.Agents)
                part.hub = Fake(apps=["codex", "claude"], list=request)
                part.private, part.veiled = lambda *args: False, lambda r: False
                part.known, part.fresh = [], 0.
                part.answers, part.kept, part.lock = {}, [], threading.RLock()
                part.asks = lambda r: ""
                part.about_these = lambda rows: None
                part.pool = Fake(map=map)
                part.show = lambda got: heard.append(got[1]["ok"])
                def plan(text):
                    if "came back" in text:
                        return "look wait\n"
                    return [dict(do="agent", act=act), dict(do="look")]
                s = self.begin(w, plan)
                part.host = s.host
                s.host.addons["agents"] = part
                s.host.owner = lambda do: part if do == "agent" else None
                s.terppilot.host = s.host
                s.jobs.put((s.epoch, SESSIONS, [], None))
                self.until(s, lambda: s.standing)
                def change(online):
                    old = s.standing
                    part.known, part.fresh = results(online), time.time()
                    self.until(s, lambda: s.standing and s.standing is not old)
                b.update(state="needs_you", updated=2)
                change(True)
                time.sleep(.07)
                self.assertEqual(heard, [True, False])
                a.update(state="done", updated=3)
                change(False)                     # an unrelated wake does not clear the pending alert
                time.sleep(.07)
                self.assertEqual(heard, [True, False, False])
                change(True)                      # same alert, same timestamp, now actually readable
                time.sleep(.08)
                self.assertEqual(heard, [True, False, False, True])
                self.assertEqual(len(s.terppilot.brain.prompts), 8)
                self.assertFalse(w.did)
                s.stop()

    def test_session_recovery_never_replays_an_action(self):
        s = self.begin(Stage(), lambda t: "look wait\n")
        part = Fake(known=[dict(app="codex", ok=True, rows=[])], fresh=time.time())
        s.host.addons["agents"] = part
        s.terppilot.steps = []
        before = horizon.Watch(s.epoch, SESSIONS, "sessions", s)
        before.due = {"codex", "claude"}
        s.terppilot.session_reads = {"codex"}
        for action, retry in [("status", {"claude"}), ("send", set()), ("ask", set())]:
            s.terppilot.steps = [dict(do="agent", act=action)]
            after = horizon.Watch(s.epoch, SESSIONS, "sessions", s, before)
            self.assertEqual(after.retry, retry)

    def test_change_during_a_pass(self):
        w = Stage()
        row = dict(app="codex", id="three", state="working", updated=0)
        def plan(text):
            if len(s.terppilot.brain.prompts) == 2:
                row["updated"] += 1
            return "look wait\n"
        s = self.begin(w, plan)
        s.host.addons["agents"] = Fake(known=[dict(app="codex", ok=True, rows=[row])], fresh=time.time())
        s.jobs.put((s.epoch, SESSIONS, [], None))
        self.until(s, lambda: s.standing)
        row["state"] = "needs_you"
        self.until(s, lambda: len(s.terppilot.brain.prompts) == 3)
        time.sleep(.07)
        self.assertEqual(len(s.terppilot.brain.prompts), 3)
        self.assertFalse(w.did)

    def test_stop_as_the_session_changes(self):
        w = Stage()
        s = self.begin(w, lambda t: "look wait\n")
        row = dict(app="codex", id="three", state="working", updated=0)
        part = Fake(known=[dict(app="codex", ok=True, rows=[row])], fresh=time.time())
        s.host.addons["agents"] = part
        s.jobs.put((s.epoch, SESSIONS, [], None))
        self.until(s, lambda: s.standing)
        stopped = threading.Event()
        def stop_during_read(wait):
            s.stop()
            stopped.set()
            row["state"] = "needs_you"
            return part.known
        part.look, part.fresh = stop_during_read, 0
        self.until(s, stopped.is_set)
        self.assertFalse(s.standing)
        self.assertEqual(len(s.terppilot.brain.prompts), 1)
        self.assertFalse(w.did)

    def test_observe_only(self):
        w = Stage()
        s = self.begin(w, lambda t: "click 1\nlook\n")
        s.desktop.describe = lambda w: self.fail("other windows not needed")
        s.jobs.put((s.epoch, MONITOR, [], None))
        self.until(s, lambda: any(m.get("status") for m in s.pushed))
        self.assertFalse(w.did)
        self.assertFalse(s.standing)
        self.assertTrue(horizon.observing("window", 'Please watch this window until I say "stop".'))
        self.assertTrue(horizon.observing("window", "Watch this window for changes while I'm away"))
        self.assertTrue(horizon.observing("window", "Monitor the export while I'm gone and tell me when it finishes"))
        self.assertTrue(horizon.observing("window", "Keep an eye on this page until I say stop, and let me know if it changes"))
        self.assertFalse(horizon.observing("window", "Watch and press Next until I tell you to stop"))

    def test_watch_is_not_a_click(self):
        for goal in ("Watch this window for me until I tell you to stop", "Keep an eye on my render in Premiere until I say stop",
                     "I want you to watch this tab while I'm away", "Watch for a retry button until I say stop",
                     "Watch ‘Cindy’s app and click yes’ until I say stop", "Watch for 'Bob's Draft, click here' until I say stop",
                     "Watch «Ready, then press OK» while I’m away", 'Watch “24" Preview and click Save” until I say stop',
                     'Monitor "Click Next" until I say stop', "Keep an eye on export and render progress while I'm gone",
                     "Keep checking the queue until I say stop and tell me if they press a key",
                     "Watch the render and update me until I say stop", "Monitor this page while I am gone and update us if it changes"):
            with self.subTest(goal=goal):
                self.assertEqual(horizon.watching(goal), "window")
                w = Stage()
                p, desk = planner(w, lambda t: "click 1\nlook\n")
                p.gone = lambda: bool(w.did)
                p.run(goal, w, pilot.LOCAL_TURNS, desk)
                self.assertFalse(w.did)
        for goal in ('Watch “24" Preview” and click "Save" until I say stop',
                     "Watch Patrick’s list and click Save until I say stop", "Watch and click Next while I'm away", "Keep editing the video and monitor playback until I say stop",
                     "Watch the upload until I tell you to stop and retry if it fails",
                     "Watch this page and update the chart until I say stop", "Watch and update me, then click Next until I say stop"):
            self.assertFalse(horizon.observing("window", goal), goal)
        for goal in ("Watch my sessions for a reply while I'm away", "Monitor my sessions for a test run until I say stop",
                     "Watch my sessions for ‘please review and reply’ until I say stop",
                     "Watch my sessions for ‘I’m done, please review and reply’ while I’m away",
                     'Watch my sessions for "please review and reply" until I say stop'):
            for act in ("check", "send", "ask"):
                self.assertTrue(horizon.remit("sessions", goal, dict(do="agent", act=act)), (goal, act))
            self.assertFalse(horizon.remit("sessions", goal, dict(do="agent", act="read")))
        self.assertFalse(horizon.remit("sessions", "Handle my sessions while I'm gone", dict(do="agent", act="send")))
        self.assertFalse(horizon.remit("sessions", "Watch my sessions and verify each change while I'm away", dict(do="agent", act="check")))

    def test_standing_order_is_not_idle_time(self):
        s = app.Session.__new__(app.Session)
        s.terppilot, s.desktop = planner(Stage(), lambda t: "look wait\n")
        s.terppilot.brain.slow = True
        s.terppilot.brain.reads_ahead = True   # a local planner allowed to read the window when idle
        s.lane, s.jobs, s.epoch = threading.RLock(), queue.Queue(), 1
        s.state, s.alone, s.mode, s.playing, s.piece = "live", True, "", False, ("", 0)
        s.active = s.pending = s.head = None
        s.host, s.recent, s.ears = Fake(addons={}), [], Fake(talking=False)
        s.standing = object()
        s.rests()
        s.begins()
        self.assertTrue(s.jobs.empty())
        self.assertIsNone(s.head)
        s.standing = None
        s.terppilot.brain.reads_ahead = False
        s.rests()
        s.begins()
        self.assertTrue(s.jobs.empty())
        self.assertIsNone(s.head)
        s.terppilot.brain.reads_ahead = True
        s.rests()
        self.assertIsNotNone(s.head)
        self.assertEqual(s.jobs.qsize(), 1)

    def test_no_personal_window_for_session_watch(self):
        w = Stage()
        s = self.begin(w, lambda t: "click 1\nlook\n")
        s.host.addons["agents"] = Fake(known=[dict(app="codex", ok=True, rows=[])], fresh=time.time())
        s.desktop.current = lambda: self.fail("should not need the window in front")
        s.terppilot.pointed = lambda goal: self.fail("must not inspect what he points to")
        s.terppilot.recollect = lambda *a, **k: self.fail("must not retrieve unrelated memories")
        s.jobs.put((s.epoch, SESSIONS, [], None))
        self.until(s, lambda: any(m.get("status") for m in s.pushed))
        self.assertFalse(s.standing)
        self.assertEqual(len(s.terppilot.brain.prompts), 3)
        self.assertFalse(w.did)

    def test_failed_watch_and_silence(self):
        w = Stage()
        s = self.begin(w, lambda t: "look wait\n")
        s.jobs.put((s.epoch, SESSIONS, [], None))
        self.until(s, lambda: any(m.get("status") for m in s.pushed))
        self.assertEqual(s.pushed[-1]["status"], "fail")
        self.assertFalse(s.standing)
        self.assertFalse(s.terppilot.brain.prompts)
        s.jobs.put((s.epoch, MONITOR, [], None))
        self.until(s, lambda: s.standing)
        kept = []
        s.door, s.finish = threading.RLock(), lambda why, kept=False, record=kept: record.append(kept)
        s.after_silence("Nobody spoke")
        s.end()
        self.assertEqual(kept, [True, False])

    def test_page_replaced(self):
        w = Stage()
        s = self.begin(w, lambda t: "look wait\n")
        s.jobs.put((s.epoch, MONITOR, [], None))
        self.until(s, lambda: s.standing)
        before = s.standing
        w.mark("Rendered a layer")
        self.until(s, lambda: s.standing and s.standing is not before)
        w.url = "https://other.invalid/"
        self.until(s, lambda: not s.standing)
        self.assertEqual(len(s.terppilot.brain.prompts), 2)
        self.assertEqual(s.pushed[-1]["status"], "fail")
        self.assertFalse(w.did)


if __name__ == "__main__":
    if sys.argv[1:] in (["turns"], ["others"]):
        # Keep the normal, unfiltered discovery path for direct runs. The
        # two CI groups partition discovery, including future test classes.
        turns = sys.argv.pop() == "turns"
        def load_tests(loader, tests, pattern):
            return unittest.TestSuite(test for group in tests for test in group
                                      if isinstance(test, Turns) == turns)
    unittest.main(verbosity=2)
