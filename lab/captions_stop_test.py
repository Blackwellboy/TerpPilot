"""Only synthetic sound, window rectangles and speech models. No capture or real windows."""
import threading
import time
import unittest
from unittest.mock import patch

import numpy as np
from captions_test import Host, Fake, captions, ears


class CaptionStop(unittest.TestCase):
    def race(self, block):
        host = Host()
        cap, listen = host.c, host.listen
        old, resume, fresh, finished = (threading.Event() for _ in range(4))
        workers, work, timers = [], [], []
        push, run = host.push, cap.run

        def observe(**m):
            push(**m)
            if host.lines == ["New speech"]:
                fresh.set()

        def track(turn):
            workers.append(threading.current_thread())
            try:
                run(turn)
            finally:
                if turn == 1:
                    finished.set()

        def wait():
            old.set()
            if not resume.wait(5):
                raise RuntimeError("test barrier never released")

        def transcribe(x, **kw):
            previous = x.max() > .1
            work.append("old" if previous else "new")
            if previous and block == "decode":
                wait()
            text = "Old speech" if previous else "New speech"
            return [Fake(text=text, no_speech_prob=0, avg_logprob=0, compression_ratio=1)], None

        def here():
            if threading.current_thread() is workers[0]:
                if block == "lookup":
                    wait()
                return None, {"use": "tiny", "device": "cpu"}
            return Fake(many=True, transcribe=transcribe), {"use": "tiny", "device": "cpu"}

        def load(*args):
            if block in ("load", "scout"):
                wait()
            if block == "lookup":
                timers[-1]()       # the old model's delayed progress notification
            def detect(sound):
                work.append("old language")
                return ("es", .99, [("es", .99)])
            return Fake(many=True, transcribe=transcribe, detect_language=detect)

        def bounds(h, rect):
            rect._obj.left, rect._obj.top, rect._obj.right, rect._obj.bottom = (
                (-1500, 50, -100, 800) if h.value == 22 else (100, 50, 1500, 800))
            return True

        def utterance(level):
            return np.r_[np.full(captions.FRAME * 26, level, np.float32),
                         np.zeros(captions.FRAME * 17, np.float32)]

        cap.here, cap.run, host.push = here, track, observe
        meeting = Fake(title="Language class", url="https://meet.google.com/abc", at={"window_id": 33})
        windows = Fake(IsWindow=lambda h: True, IsIconic=lambda h: False, GetWindowRect=bounds)
        with patch.object(captions, "u", windows), \
                patch.object(captions.native, "titles", return_value=[(22, 1, "Film - VLC")]), \
                patch.object(captions.parts, "now", return_value={"ears":{"use":"auto"}, "brain":{"use":"none"}}), \
                patch.object(ears, "voices", return_value=None), patch.object(ears, "many", return_value="tiny"), \
                patch.object(ears, "load", side_effect=load), \
                patch.object(captions.threading, "Timer", side_effect=lambda t, fn: timers.append(fn) or Fake(start=lambda: None, cancel=lambda: None)):
            try:
                cap.serve({"act":"on", "from":None if block == "scout" else "es"}, meeting)
                listen.ring.put(utterance(.3))
                self.assertTrue(old.wait(2), host.notes)
                self.assertEqual((cap.window, cap.screen), (33, 0))
                cap.paint([["Previous line", False]])
                started = time.perf_counter()
                cap.serve(cap.quick("stop the captions", meeting), meeting)
                elapsed = time.perf_counter() - started
                self.assertLess(elapsed, .5)
                self.assertFalse(resume.is_set() or cap.on or host.lines or listen.also)
                mark = len(host.sent)
                cap.serve({"act":"on", "from":"fr"}, Fake(title="Editor", at={"window_id": 77}))
                listen.ring.put(utterance(-.3))
                self.assertTrue(fresh.wait(2), host.notes)
                self.assertEqual((cap.window, cap.screen), (22, 1))
                resume.set()
                self.assertTrue(finished.wait(2))
                shown = [m["lines"] for _, m in host.sent[mark:] if m["t"] == "captions"]
                print(block, "stop_ms", round(elapsed * 1000, 2), "decodes", work, "shown", shown, flush=True)
                self.assertEqual(shown, [[["New speech", False]]])
                self.assertEqual(host.lines, ["New speech"])
                self.assertTrue(cap.on and listen.also)
                self.assertNotIn("Old speech", str((host.sent[mark:], cap.boards["spoken"].kept)))
                self.assertEqual(work, ["old", "new"] if block == "decode" else ["new"])
                if block != "decode":
                    self.assertIsNone(cap.own)
                self.assertIsNone(cap.scout)
                self.assertFalse(host.notes)
            finally:
                resume.set()
                cap.close()
                for worker in workers:
                    worker.join(2)
                    self.assertFalse(worker.is_alive())

    def test_stalled_decode(self):
        self.race("decode")

    def test_stalled_load(self):
        self.race("load")

    def test_stalled_lookup(self):
        self.race("lookup")

    def test_stalled_language_load(self):
        self.race("scout")


if __name__ == "__main__":
    unittest.main()
