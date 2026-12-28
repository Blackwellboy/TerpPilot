"""Windows sharing violations while starting, editing and removing saved plans.
Only a synthetic habits.json. No watcher, task scheduler or desktop is started.
"""
import ctypes
import json
import sys
import tempfile
import threading
import unittest
from contextlib import contextmanager, ExitStack
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import habits, pc


@contextmanager
def held(path):
    handle = habits.k.CreateFileW(str(path), 0x80000000, 0, None, 3, 0, None)
    if handle == habits.BAD:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        yield
    finally:
        habits.k.CloseHandle(handle)


class Saves(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "habits.json"
        self.seed = dict(routines={"morning": dict(steps=["read the sample"])},
                         schedules=[dict(id=1, request="read the sample", next=2000000000),
                                    dict(id=2, request="read the other sample", next=2000000001)],
                         watchers=[dict(id=3, what="ready", kind="shows")],
                         missed=[], late=[], next=4, course={})
        self.raw = json.dumps(self.seed).encode()
        self.path.write_bytes(self.raw)
        self.enterContext(patch.object(pc, "barred", return_value=""))
        self.enterContext(patch.object(habits, "k", Fake(CreateFileW=habits.k.CreateFileW,
                          CloseHandle=habits.k.CloseHandle, SetEvent=Mock())))

    def start(self):
        h = habits.Habits.__new__(habits.Habits)
        h.host, h.path, h.unread, h.lock = Mock(), self.path, False, threading.RLock()
        h.state = dict(routines={}, schedules=[], watchers=[], missed=[], late=[], next=1, course={})
        h.wake, h.show, h.bell, h.starter = None, Mock(), Mock(), Mock()
        h.late = Fake(rows=[], drop=Mock())
        h.load()
        return h

    def test_short_hold(self):
        with ExitStack() as hold:
            hold.enter_context(held(self.path))
            with patch.object(pc.time, "sleep", side_effect=lambda _: hold.close()) as delay:
                h = self.start()
        delay.assert_called_once()
        self.assertEqual(h.state, self.seed)
        self.assertEqual(self.path.read_bytes(), self.raw)

    def test_held_at_start(self):
        with held(self.path):
            h = self.start()
        self.assertTrue(h.unread)
        h.tell_windows()
        h.wakers()
        self.assertFalse(h.bell.mock_calls or h.starter.mock_calls)
        with self.assertRaisesRegex(pc.Trouble, "could not be read"):
            h.write({"new": dict(steps=["read another sample"])})
        with self.assertRaises(pc.Trouble):
            h.put("schedules", dict(request="another sample", next=2000000002))
        self.assertFalse(h.state["routines"] or h.state["schedules"])
        self.assertEqual(self.path.read_bytes(), self.raw)
        self.assertEqual(self.start().state, self.seed)

    def test_held_after_start(self):
        for kind, row in (("schedules", 1), ("watchers", 3), ("routines", "morning")):
            with self.subTest(kind=kind):
                self.path.write_bytes(self.raw)
                h = self.start()
                msg = dict(do="remove", **({"name": row} if kind == "routines" else {"id": row}))
                with held(self.path), self.assertRaises(pc.Trouble):
                    h.clicked(msg)
                self.assertEqual(self.path.read_bytes(), self.raw)
                self.assertEqual(h.state, self.seed)
                h.show.assert_not_called()
                other = dict(steps=["read another sample"])
                h.write({"other": other})
                h = self.start()
                want = dict(self.seed, routines=dict(self.seed["routines"], other=other))
                self.assertEqual(h.state, want)
                h.clicked(msg)
                if kind == "routines":
                    del want[kind][row]
                else:
                    want[kind] = [x for x in want[kind] if x["id"] != row]
                self.assertEqual(self.start().state, want)
                self.assertFalse(self.path.with_suffix(".json.new").exists())

    def test_first_commit_also_removes_the_linked_offer(self):
        h = self.start()
        plans = h.state["schedules"]
        offers = h.state["late"] = [dict(id=x["id"], request=x["request"], at=100, why="asleep") for x in plans]
        h.late = habits.late.Late(h.host, over=h.dealt)
        h.late.rows = [dict(id=x["id"], ask=x["request"], entry=x, when="") for x in offers]
        h.save()
        with patch.object(h, "save", side_effect=pc.Busy("interrupted")), self.assertRaises(pc.Busy):
            h.take("schedules", plans[:1], True)
        self.assertIs(h.state["late"], offers)
        self.assertEqual(len(h.late.rows), 2)
        # Only the first commit can succeed. Later housekeeping cannot fix the file.
        saved = h.save
        def once():
            saved()
            h.save = Mock(side_effect=pc.Busy("interrupted"))
        h.save = once
        h.take("schedules", plans[:1], True)
        self.assertEqual([r["id"] for r in h.late.rows], [2])
        self.assertEqual(self.start().state, dict(self.seed, schedules=plans[1:], late=offers[1:]))

    def test_requested_removal_vs_expiry(self):
        h = self.start()
        row = h.state["schedules"][0]
        with patch.object(h, "save", side_effect=pc.Busy("interrupted")):
            with self.assertRaises(pc.Busy):
                h.take("schedules", [row], True)
            self.assertEqual(h.state, self.seed)
            self.assertIs(h.state["schedules"][0], row)
            self.assertEqual(h.take("schedules", [row]), [row])
            self.assertEqual(h.state["schedules"], self.seed["schedules"][1:])


if __name__ == "__main__":
    unittest.main(verbosity=2)
