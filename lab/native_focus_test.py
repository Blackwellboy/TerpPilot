"""Foreground changes during a menu, using only synthetic window handles."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import native


class Focus(unittest.TestCase):
    def setUp(self):
        self.front, self.style, self.clock = 1, 0, 0.
        self.ids = {1: (10, 100), 2: (20, 200), 3: (30, 300), 4: (21, 200), 5: (22, 200)}
        self.owners, self.calls = {}, []

        def identity(hwnd, out):
            thread, out._obj.value = self.ids.get(hwnd, (0, 0))
            return thread

        api = Fake(GetForegroundWindow=lambda: self.front, IsWindow=self.ids.__contains__,
                   GetWindowLongW=lambda hwnd, index: self.style, GetWindowThreadProcessId=identity)
        self.enterContext(patch.object(native, "u", api))
        self.enterContext(patch.object(native, "home", self.owners.get))
        self.enterContext(patch.object(native, "time", Fake(perf_counter=lambda: self.clock, sleep=self.tick)))

    def tick(self, seconds):
        self.clock += seconds

    def bring(self, pid, window_id):
        self.calls.append((pid, window_id))
        self.front = window_id

    def test_no_restore_over_a_user_switch_even_on_stop(self):
        for other in (3, 4):                    # also a different window of the target program
            self.front = 1
            with self.assertRaises(InterruptedError):
                with native.keep_focus(2, self.bring):
                    self.front = other
                    raise InterruptedError()
            self.assertEqual((self.front, self.calls), (other, []))

    def test_a_switch_during_a_retry_ends_restoration(self):
        def refused(pid, window_id):
            self.calls.append((pid, window_id))
            self.front = 3

        with native.keep_focus(2, refused):
            self.front = 2
        self.assertEqual((self.front, self.calls), (3, [(100, 1)]))

    def test_user_switch_at_last_check_wins(self):
        def style(hwnd, index):
            self.front = 3
            return 0

        native.u.GetWindowLongW = style
        with native.keep_focus(2, self.bring):
            self.front = 2
        self.assertEqual((self.front, self.calls), (3, []))

    def test_cross_process_owner_and_replaced_target_do_not_count(self):
        self.owners[3] = 2
        with native.keep_focus(2, self.bring):
            self.front = 3
        self.front = 1
        with native.keep_focus(2, self.bring):
            self.front, self.ids[2] = 2, (29, 290)
        self.assertEqual(self.calls, [])

    def test_target_and_its_owned_dialogs_hand_back_the_keyboard(self):
        self.owners.update({4: 2, 5: 4})
        for front in (2, 4, 5):
            self.calls.clear()
            with native.keep_focus(2, self.bring) as focus:
                self.front = front
            self.assertTrue(focus.back)
            self.assertEqual((self.front, self.calls), (1, [(100, 1)]))

    def test_closed_dialog_hands_back_only_from_its_original_owner(self):
        self.owners[4] = 2
        with native.keep_focus(4, self.bring):
            del self.ids[4]
            self.front = 2
        self.assertEqual(self.calls, [(100, 1)])
        self.calls.clear()
        with native.keep_focus(2, self.bring):
            del self.ids[2]
            self.front = 3
        self.assertEqual(self.calls, [])

    def test_transient_no_foreground_settles_before_restore(self):
        def activate(seconds):
            self.tick(seconds)
            if not self.front:
                self.front = 2

        native.time.sleep = activate
        with native.keep_focus(2, self.bring):
            self.front = None
        self.assertEqual((self.front, self.calls), (1, [(100, 1)]))

    def test_never_restore_a_reused_handle_or_finished_bar(self):
        with native.keep_focus(2, self.bring):
            self.front = 2
            self.ids[1] = (91, 900)
        self.assertEqual(self.calls, [])
        self.front = 1
        with native.keep_focus(2, self.bring):
            self.front, self.style = 2, 0x08000000
        self.assertEqual(self.calls, [])

    def test_retries_stay_bounded_when_windows_refuses(self):
        def refused(pid, window_id):
            self.calls.append((pid, window_id))

        with native.keep_focus(2, refused) as focus:
            self.front = 2
        self.assertFalse(focus.back)
        self.assertEqual(self.calls, [(100, 1)] * 3)


if __name__ == "__main__":
    unittest.main()
