"""F114. Test the OBS controller with in-memory replies only, no OBS or audio."""
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace as Box
import unittest
from unittest.mock import patch


def load_obs():
    path = Path(__file__).resolve().parents[1] / "src" / "obs.py"
    spec = importlib.util.spec_from_file_location("obs", path)
    module = importlib.util.module_from_spec(spec)
    stubs = dict(media=Box(spoken=lambda n: f"{n} seconds"), pc=Box(Trouble=RuntimeError),
                 plain=Box(), privacy=Box(names=Box(hides=lambda **k: False)), reflex=Box(), stage=Box(),
                 system=Box(listed=", ".join), words=Box(clean=lambda text: text.lower().split(), strange=lambda *a: ([], 1)),
                 pilot=Box(MORE="", No=ValueError), undo=Box(note=lambda *a: None, gone=str, big=str.capitalize,
                 setting=lambda host, kind, said, was, read, put, **kwargs: setattr(host, "back", lambda: put(was))))
    with patch.dict(sys.modules, stubs):
        spec.loader.exec_module(module)
    return module


obs = load_obs()


class Studio:
    def __init__(self):
        self.inputs = {"Desk": ["A", False], "Guest": ["B", True], "Booth": ["C", False]}
        self.writes, self.stuck, self.reject = [], None, None
        self.active, self.paused, self.joins = True, True, 0

    def connect(self, port, password, knock):
        self.joins += 1
        line = Box(port=port, password=password, closed=False, ask=self.ask)
        line.alive = lambda: not line.closed
        line.close = lambda: setattr(line, "closed", True)
        return line

    def ask(self, kind, **d):
        if kind == "GetStreamStatus":
            return dict(outputActive=False)
        if kind == "GetRecordStatus":
            return dict(outputActive=self.active, outputPaused=self.paused, outputDuration=9000)
        if kind == "GetSceneList":
            return dict(currentProgramSceneName="Studio")
        if kind == "GetSpecialInputs":
            return dict(mic1=next(iter(self.inputs), None))
        if kind == "GetInputList":
            return dict(inputs=[dict(inputName=n, inputUuid=u, inputKind="wasapi_input_capture")
                                for n, (u, _) in self.inputs.items()])
        if kind in ("GetInputMute", "SetInputMute"):
            name = d.get("inputName")
            if d.get("inputUuid"):
                name = next((n for n, (uid, _) in self.inputs.items() if uid == d["inputUuid"]), None)
            if name not in self.inputs:
                raise obs.Trouble("input missing")
            if kind == "GetInputMute":
                return dict(inputMuted=self.inputs[name][1])
            self.writes.append((name, d["inputMuted"]))
            if name == self.reject:
                raise obs.Refused(600, "not available")
            if name != self.stuck:
                self.inputs[name][1] = d["inputMuted"]
            return {}
        raise AssertionError((kind, d))


class Restore(unittest.TestCase):
    def setUp(self):
        self.studio = Studio()
        self.inputs = self.studio.inputs
        self.host = Box(data=".", said="", approve=lambda *a: True, terppilot=Box(wish=lambda: self.host.said))
        self.controller = obs.Obs(self.host)
        self.controller.key = lambda: (4455, "")
        self.controller.until = lambda read, seconds: read()
        self.enterContext(patch.object(obs, "Wire", self.studio.connect))
        self.enterContext(patch.object(obs, "there", lambda: True))

    def ask(self, command="mute", name=""):
        self.host.said = f"{command} {name or 'my microphone'} in OBS"
        return self.controller.serve(dict(act=command, name=name))

    def no_open(self):
        self.studio.writes.clear()
        with self.assertRaises(obs.Trouble):
            self.ask("unmute")
        self.assertEqual([], self.studio.writes)

    def test_paused_running_and_stopped(self):
        self.host.said = "am i recording"
        status = lambda: self.controller.serve(self.controller.quick(self.host.said))
        self.assertIn("paused at 9 seconds", status())
        self.assertIn("paused", self.controller.record("start"))
        self.studio.paused = False
        self.assertIn("running", status())
        self.studio.active = False
        self.assertIn("not recording", status())
        self.assertFalse(self.studio.writes)

    def test_start_acknowledged_but_already_paused(self):
        self.studio.active = False
        original = self.controller.wire().ask

        def start(kind, **d):
            if kind == "StartRecord":
                self.studio.active = True
                return {}
            return original(kind, **d)
        self.controller.on.ask = start
        self.assertIn("paused", self.controller.record("start") or "")

    def test_reconnect_renamed_input(self):
        self.ask()
        self.controller.on.close()
        self.inputs["Studio"] = self.inputs.pop("Desk")
        self.studio.writes.clear()
        self.ask("unmute")
        self.assertEqual(2, self.studio.joins)
        self.assertCountEqual([("Studio", False), ("Booth", False)], self.studio.writes)

    def test_same_name_replaced(self):
        self.ask()
        self.inputs["Desk"] = ["replacement", True]
        self.studio.writes.clear()
        self.ask("unmute")
        self.assertEqual([("Booth", False)], self.studio.writes)

    def test_only_the_previously_muted_input_remains(self):
        self.ask()
        self.inputs.pop("Desk")
        self.inputs["Booth"][1] = False
        self.no_open()

    def test_second_unmute_leaves_guest_muted(self):
        self.ask()
        self.ask("unmute")
        self.no_open()

    def test_no_identity_after_legacy_reconnect(self):
        for v in self.inputs.values():
            v[0] = None
        self.ask()
        self.controller.on.close()
        self.no_open()

    def test_single_changed_while_approval_was_open(self):
        self.ask()
        self.host.terppilot.wish = lambda: "What does this page say?"

        def approve(*args):
            self.inputs["Desk"][1] = False
            return True
        self.host.approve = approve
        self.no_open()

    def test_reconnect_different_endpoint(self):
        self.ask()
        self.controller.key = lambda: (4467, "")
        self.no_open()

    def test_already_muted_mic_opened_during_approval(self):
        self.host.terppilot.wish = lambda: "What does this page say?"

        def approve(*args):
            self.inputs["Guest"][1] = False
            return True
        self.host.approve = approve
        with self.assertRaises(obs.Trouble):
            self.ask()
        self.assertFalse(self.studio.writes)

    def test_named_unmute_revokes_ownership(self):
        self.ask()
        self.ask("unmute", "Desk")
        self.inputs["Desk"][1] = True
        self.studio.writes.clear()
        self.ask("unmute")
        self.assertEqual([("Booth", False)], self.studio.writes)

    def test_rejected_approval_keeps_targets(self):
        self.ask()
        self.studio.writes.clear()
        self.host.terppilot.wish = lambda: "What does this page say?"
        self.host.approve = lambda *a: False
        with self.assertRaises(obs.No):
            self.ask("unmute")
        self.assertFalse(self.studio.writes)
        self.host.approve = lambda *a: True
        self.ask("unmute")
        self.assertEqual([("Desk", False), ("Booth", False)], self.studio.writes)

    def test_disconnect_during_second_order_no_replay(self):
        line = self.controller.wire()
        original = line.ask

        def disconnect(kind, **d):
            if kind == "SetInputMute" and self.studio.writes:
                line.close()
                raise obs.Trouble("OBS stopped answering")
            return original(kind, **d)
        line.ask = disconnect
        with self.assertRaises(obs.Trouble):
            self.ask()
        self.assertEqual([("Desk", True)], self.studio.writes)
        self.ask("unmute")
        self.assertEqual([("Desk", True), ("Desk", False)], self.studio.writes)

    def test_regular_start_and_stop(self):
        self.studio.active = self.studio.paused = False
        line = self.controller.wire()
        original = line.ask

        def issue(kind, **d):
            if kind in ("StartRecord", "StopRecord"):
                self.studio.active = kind == "StartRecord"
                return {}
            return original(kind, **d)
        line.ask = issue
        self.assertIsNone(self.controller.record("start"))
        self.assertTrue(self.studio.active)
        self.assertIsNone(self.controller.record("stop"))
        self.assertFalse(self.studio.active)

    def test_partial_refusal_and_retry(self):
        self.studio.reject = "Booth"
        with self.assertRaises(obs.Refused):
            self.ask()
        self.studio.reject = None
        self.ask("unmute")
        self.assertEqual([("Desk", True), ("Booth", True), ("Desk", False)], self.studio.writes)

    def test_false_unmute_acknowledgement_and_retry(self):
        self.ask()
        self.studio.stuck = "Desk"
        with self.assertRaises(obs.Trouble):
            self.ask("unmute")
        self.studio.stuck = None
        self.studio.writes.clear()
        self.ask("unmute")
        self.assertIn(("Desk", False), self.studio.writes)
        self.assertFalse(any(name == "Guest" for name, _ in self.studio.writes))
        self.assertFalse(self.inputs["Booth"][1])

    def test_failed_mute_cannot_claim_later_manual_mute(self):
        self.studio.stuck = "Desk"
        with self.assertRaises(obs.Trouble):
            self.ask()
        self.studio.stuck = None
        self.inputs["Desk"][1] = True
        self.studio.writes.clear()
        try:
            self.ask("unmute")
        except obs.Trouble:
            pass
        self.assertTrue(self.inputs["Desk"][1])
        self.assertNotIn(("Desk", False), self.studio.writes)

    def test_approved_target_replaced(self):
        self.ask()
        self.host.terppilot.wish = lambda: "What does this page say?"

        def approve(*args):
            self.inputs["Desk"] = ["replacement", True]
            return True
        self.host.approve = approve
        self.no_open()

    def test_undo_replaced_target(self):
        self.ask()
        self.inputs["Desk"] = ["replacement", True]
        self.studio.writes.clear()
        with self.assertRaises(obs.Trouble):
            self.host.back()
        self.assertFalse(self.studio.writes)

    def test_legacy_second_mute_and_undo(self):
        for v in self.inputs.values():
            v[0] = None
        self.ask()
        self.inputs["Desk"][1] = False
        self.ask()
        self.ask("unmute")
        self.assertEqual([False, True, False], [v[1] for v in self.inputs.values()])
        self.ask()
        self.host.back()
        self.inputs["Booth"][1] = True
        self.ask()
        self.ask("unmute")
        self.assertEqual([False, True, True], [v[1] for v in self.inputs.values()])

    def test_legacy_single_and_named_source(self):
        self.inputs.clear()
        self.inputs.update(Desk=[None, True])
        self.ask("unmute")
        self.assertEqual([("Desk", False)], self.studio.writes)
        self.inputs.update(Guest=[None, True])
        self.ask("unmute", "Guest")
        self.assertFalse(self.inputs["Guest"][1])


if __name__ == "__main__":
    unittest.main(verbosity=2)
