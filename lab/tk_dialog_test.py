"""Scripted Tk menu dispatch. No real windows, input, screenshots or planner."""
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import pilot
import tkmenu


class TkDialog(unittest.TestCase):
    def choose(self, *, blocked=True, boxes=(2,), owner=1, pid=21, thread=31, previous=(1,),
               kind="#32770", saw=None, stop=False, yes=True):
        row = dict(id=4, role="Button", seen=True, label="File", box=(5, 6, 65, 26))
        sight = Fake(ready=lambda w, r: (r, "before"), scene=lambda *a: "File", after=lambda *a: saw)
        window = Fake(at=dict(window_id=1, pid=21), rows={4: row}, sight=sight, look=lambda: window)
        offer = tkmenu.Offer((4, "File", 1, 21, 31), (("Save As", True, 9, 0, ()),), time.monotonic() + 45)
        step = offer.bind(dict(do="menu", path=["File", "Save As"]), window)
        job = Fake(goal="Choose Save As in File", window=window, steps=[], guest=False, past=Fake(count=0),
                   pressed=None, unfolded="", served=0, agreed=set(), waited=0, host=None, approval_count=0,
                   meant=None, goes_on=None, typed=None, approve=Mock(return_value=yes), check=Mock(),
                   emit=Mock(), touch=Mock(), learn=Mock(), follow=Mock(), landed=Mock(), behind=Mock(),
                   risk=lambda *a: None, struck=lambda *a: None, keeps=lambda *a: None, beside=lambda *a: {},
                   menued=pilot.TerpPilot.menued, knob=pilot.TerpPilot.knob, spot=lambda s, w, r: (s, r))
        menu = Fake(hwnd=1, pid=21, tid=31, before=set(previous), sent=False)

        def dispatch():
            self.assertTrue(job.approve.called)
            menu.sent = True

        def popups(hwnd):
            self.assertEqual(hwnd, 1)
            if stop:
                job.check.side_effect = pilot.Halt
            return boxes

        menu.press = Mock(side_effect=dispatch)
        native = Fake(kind=lambda h: pilot.tk.KIND if h == 1 else kind, home=lambda h: owner, popups=popups,
                      u=Fake(IsWindowEnabled=lambda h: h != 1 or not blocked, IsWindowVisible=lambda h: True,
                             IsWindow=lambda h: True))
        with patch.object(tkmenu, "Menu", return_value=menu), patch.object(tkmenu, "thread", lambda h: 31 if h == 1 else thread), \
                patch.multiple(pilot, native=native, gaming=Fake(closed=lambda h: False, owner=lambda h: 21 if h == 1 else pid),
                               proof=Fake(Press=lambda *a: Fake(sure=False)), handover=Fake(above=lambda pid: False),
                               door=Fake(ask=Mock()), java=Fake(waits=lambda h: False), held=Fake(let_go=Mock()),
                               undo=Fake(about=lambda *a: Mock())):
            try:
                return pilot.TerpPilot.act(job, step, window, menu_offer=offer)
            finally:
                job.approve.assert_called_once()
                self.assertEqual(menu.press.call_count, int(yes))
                self.assertIs(job.window, window)

    def test_new_owned_modal_needs_a_fresh_look_even_when_the_client_did_not_change(self):
        for saw in (None, "elsewhere"):
            with self.subTest(saw=saw):
                result = self.choose(saw=saw)
                self.assertIs(result, pilot.MENU_DIALOG)

    def test_unchanged_client_and_no_dialog_still_stops(self):
        with self.assertRaises(tkmenu.Unconfirmed):
            self.choose(blocked=False, boxes=())
        self.assertIsNone(self.choose(blocked=False, boxes=(), saw="here"))

    def test_unrelated_or_existing_popup_never_redirects_the_next_step(self):
        for case in (dict(previous=()), dict(previous=(1, 2)), dict(owner=None), dict(owner=7), dict(pid=22), dict(thread=32),
                     dict(kind="#32768"), dict(boxes=(2, 3)), dict(boxes=()), dict(owner=7, saw="elsewhere")):
            with self.subTest(case=case), self.assertRaises(tkmenu.Unconfirmed):
                self.choose(**case)

    def test_stop_during_dialog_check_and_declined_approval(self):
        with self.assertRaises(pilot.Halt):
            self.choose(stop=True)
        with self.assertRaises(PermissionError):
            self.choose(yes=False)


if __name__ == "__main__":
    unittest.main()
