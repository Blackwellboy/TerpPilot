"""OBS window fallback. Exercise the real controller methods on simulated UIA elements only."""
import ast
from pathlib import Path
import re
from types import SimpleNamespace as Box
import unittest
from unittest.mock import patch

from obs_restore_test import obs, Studio


def controller():
    # Importing system starts native clients. Compile only the recording path.
    file = Path(__file__).resolve().parents[1] / "src" / "system.py"
    tree = ast.parse(file.read_text("utf-8"))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "System")
    cls.body = [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name in ("serve", "do_record", "button")]
    tree.body = [cls]
    page = Box(U=Box(IUIAutomationInvokePattern=object()), comtypes=Box(COMError=OSError))
    env = dict(re=re, Trouble=obs.Trouble, undo=obs.undo, page=page, until=lambda test, *args: any(test() for _ in range(8)))
    exec(compile(tree, str(file), "exec"), env)
    return env["System"](), page


class Button:
    def __init__(self, name, invoke):
        self.CurrentName, self.Invoke = name, invoke
        self.state, self.available = 0, False

    def GetCurrentPattern(self, n):
        assert n == 10000
        return self

    def QueryInterface(self, interface):
        return self

    def GetCurrentPropertyValue(self, prop):
        return {30086: self.state, 30041: self.available}[prop]


class Window(unittest.TestCase):
    def setUp(self):
        s, page = controller()
        self.actions = []
        self.ctl = s
        s.obs, s.layouts, s.files = ("obs64.exe", "Panel."), [], Box(places={})
        s.host = Box(data=".", said="start recording")
        s.allowed = lambda *a: None
        s.host.obs = obs.Obs(s.host)
        s.host.obs.known = lambda: False
        s.windows = lambda: [(101, 123, "obs64.exe")]
        self.record = Button("Stop Recording", self.toggle)
        self.pause = Button("Pause Recording", self.toggle_pause)
        page.client = lambda: Box(ElementFromHandle=lambda h: self, CreatePropertyCondition=lambda prop, v: v)

    def FindFirst(self, scope, name):
        if name == "Panel.recordButton":
            return self.record
        self.assertEqual(name, "Panel.pauseRecordButton")
        return self.pause

    def toggle(self):
        self.actions.append("record")
        self.record.CurrentName = "Stop Recording" if self.record.CurrentName == "Start Recording" else "Start Recording"

    def toggle_pause(self):
        self.actions.append("pause")
        self.pause.CurrentName = "Unpause Recording" if self.pause.CurrentName == "Pause Recording" else "Pause Recording"

    def run_step(self, to="start"):
        return self.ctl.serve(dict(act="record", to=to), None)

    def test_paused_by_label(self):
        self.pause.CurrentName = "Unpause Recording"
        self.assertIn("is paused", self.run_step())
        self.assertFalse(self.actions)

    def test_paused_by_toggle(self):
        self.pause.state, self.pause.available = 1, True
        self.assertIn("is paused", self.run_step())
        self.assertFalse(self.actions)

    def test_paused_with_shortcut_in_label(self):
        self.pause.CurrentName = "Unpause Recording (F12)"
        self.assertIn("is paused", self.run_step())
        self.assertFalse(self.actions)

    def test_already_paused_no_second_press(self):
        self.pause.CurrentName = "Resume Recording"
        self.assertIsNone(self.run_step("pause"))
        self.assertFalse(self.actions)

    def test_missing_pause_after_start(self):
        self.record.CurrentName = "Start Recording"
        self.pause = None
        self.assertIn("cannot tell", self.run_step() or "")
        self.assertEqual(["record"], self.actions)

    def test_fresh_start_immediately_paused(self):
        self.record.CurrentName = "Start Recording"
        self.pause.CurrentName = "Resume Recording"
        self.assertIn("is paused", self.run_step() or "")
        self.assertEqual(["record"], self.actions)

    def test_missing_pause_button(self):
        self.pause = None
        self.assertIn("cannot tell", self.run_step())
        self.assertFalse(self.actions)

    def test_default_zero_does_not_prove_active(self):
        self.pause.CurrentName = ""
        self.assertIn("cannot tell", self.run_step())
        self.assertFalse(self.actions)

    def test_unreadable_button(self):
        self.pause.CurrentName = ""
        self.pause.GetCurrentPropertyValue = lambda n: (_ for _ in ()).throw(OSError("element unavailable"))
        self.assertIn("cannot tell", self.run_step())
        self.assertFalse(self.actions)

    def test_indeterminate_toggle(self):
        self.pause.available, self.pause.state, self.pause.CurrentName = True, 2, ""
        self.assertIn("cannot tell", self.run_step())
        self.assertFalse(self.actions)

    def test_unknown_pause_never_toggles(self):
        self.pause.CurrentName = ""
        with self.assertRaisesRegex(obs.Trouble, "cannot tell"):
            self.run_step("pause")
        self.assertFalse(self.actions)

    def test_toggle_off_and_non_english_title(self):
        self.pause.available, self.pause.CurrentName = True, ""
        self.record.CurrentName = "Detener Grabación"
        self.assertEqual("It is already recording.", self.run_step())
        self.assertFalse(self.actions)

    def test_normal_lifecycle(self):
        self.record.CurrentName = "Start Recording"
        self.assertIsNone(self.run_step())
        self.assertEqual("It is already recording.", self.run_step())
        self.assertIsNone(self.run_step("pause"))
        self.assertIsNone(self.run_step("resume"))
        self.assertIsNone(self.run_step("stop"))
        self.assertEqual("It is not recording.", self.run_step("stop"))
        self.assertEqual(["record", "pause", "pause", "record"], self.actions)

    def test_remote_has_priority(self):
        studio = Studio()
        remote = self.ctl.host.obs
        remote.known = lambda: True
        remote.key = lambda: (4455, "")
        self.ctl.windows = lambda: self.fail("unexpected window access")
        with patch.object(obs, "Wire", studio.connect), patch.object(obs, "there", lambda: True):
            self.assertIn("is paused", self.run_step())
        self.assertFalse(studio.writes or self.actions)


if __name__ == "__main__":
    unittest.main(verbosity=2)
