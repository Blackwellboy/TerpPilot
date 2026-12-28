"""Exercise actual speech requests with a fake connection. No microphone, desktop, account or server."""
import json
import os
from pathlib import Path
import sys
import threading
from types import SimpleNamespace as Fake
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import nearby
import speech
unused = {name: Fake() for name in "accounts brain configure doctor extras line native options pc recipe sites".split()}
with patch.dict(sys.modules, unused, privacy=Fake(secret=lambda s: False, names=Fake(hides=lambda **k: False)), host=Fake(ADDONS={}), voice=Fake(VOICES=[])):
    import ears
    import likely
    import choices

ADDRESS = "https://speech.example/team/v1"
KEY, VALUE = "TEST_SPEECH_KEY", "only-a-pretend-password"
SOUND = np.zeros(8000, np.float32)
WAV = nearby.clip(np.full(800, .1, np.float32))
PROMPT = "TerpPilot, Terp, Marlo, Kubek"


class Requests(unittest.TestCase):
    def setUp(self):
        self.sent, self.answers = [], []
        self.opening = lambda: None
        self.sock = Fake(settimeout=lambda wait: None)
        self.enterContext(patch.dict(os.environ, {KEY: VALUE}))
        self.enterContext(patch.dict(sys.modules, ears=ears))
        self.enterContext(patch.object(nearby.socket, "create_connection", side_effect=AssertionError("network")))
        self.enterContext(patch.object(nearby.Line, "open", side_effect=self.connect))
        self.enterContext(patch.object(nearby.Line, "stale", return_value=False))
        self.desk = Fake(front=7, shy=lambda h: False, inside=lambda h: ["Kubek"], names=lambda h: [])
        self.names = likely.Around(self.desk, taught=lambda: ["Marlo"])
        self.names.far = True
        self.names.busy.acquire()
        self.names.read(7)
        self.hear = nearby.Hears(dict(address=ADDRESS, names_at=ADDRESS))
        self.addCleanup(self.hear.close)

    def connect(self):
        self.opening()
        return Fake(sock=self.sock, request=self.request, getresponse=self.answer, close=lambda: None)

    def request(self, method, path, body, headers):
        self.sent.append((path, body, headers.get("Authorization")))

    def answer(self):
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        status, value = answer() if callable(answer) else answer
        return Fake(status=status, will_close=False, length=0, read=lambda n: value if isinstance(value, bytes) else json.dumps(value).encode())

    def ask(self):
        rows, _ = self.hear.ask(SOUND, "en", likely=self.names)
        return " ".join(r.text for r in rows)

    def test_privacy_on_connect_and_retry(self):
        self.answers = [(200, dict(text="stop"))] * 2 + [OSError(), (200, dict(text="stop"))]
        self.opening = lambda: setattr(self.desk, "shy", lambda h: True)
        self.assertEqual(self.ask(), "stop")
        self.desk.shy = lambda h: False
        self.assertEqual(self.ask(), "stop")
        self.assertEqual(self.ask(), "stop")
        self.assertEqual([PROMPT.encode() in body for _, body, _ in self.sent], [False, True, True, False])
        self.assertNotIn(b'prompt', self.sent[-1][1])

    def test_echo_and_stop(self):
        repeated = (200, dict(text=PROMPT + ". Stop."))
        self.answers = [repeated, (200, dict(text="stop")), repeated, repeated]
        self.assertEqual(ears.read(self.hear, SOUND, self.names, prompt=True), "stop")
        self.assertNotIn(b'prompt', self.sent[-1][1])
        self.assertEqual(self.ask(), "")

    def test_transient_error_and_prompt_refusal(self):
        ok = (200, dict(text="stop"))
        self.answers = [(500, {}), ok, ok, (400, {}), ok, ok]
        self.assertEqual([self.ask() for _ in range(4)], ["stop"] * 4)
        self.assertEqual([PROMPT.encode() in body for _, body, _ in self.sent], [True, False, True, True, False, False])
        self.assertTrue(all(b"verbose_json" in body and b"\r\nen\r\n" in body for _, body, _ in self.sent))

    def test_discovery_scope(self):
        models = (200, [dict(id="whisper-1", owned_by="koboldcpp")])
        self.answers = [models, (200, [])] * 2 + [(200, dict(transcribe=True))]
        self.assertTrue(nearby.offers(ADDRESS, KEY)["ears"])
        self.assertEqual(self.sent, [(f"/team/v1/{path}", None, "Bearer " + VALUE) for path in ("models", "audio/voices")])
        self.assertTrue(nearby.offers(ADDRESS)["ears"])
        self.assertEqual(self.sent[-1], ("/team/api/extra/version", None, None))

    def test_cancel_then_discover(self):
        halt = threading.Event()
        self.answers = [lambda: (halt.set() or 200, ["whisper-1"]), (200, ["whisper-1"]), (200, [])]
        self.assertIsNone(nearby.offers(ADDRESS, KEY, halt=halt))
        self.assertEqual(len(self.sent), 1)
        self.assertTrue(nearby.offers(ADDRESS, KEY, halt=threading.Event())["ears"])

    def test_stop_inside_trial(self):
        want, halt = dict(address=ADDRESS), threading.Event()
        wait = choices.wait
        def after_worker(threads, seconds, stop):
            # Let the worker finish before the settings thread can close its socket.
            threads[0].join(1)
            self.assertFalse(threads[0].is_alive())
            return wait(threads, seconds, stop)

        def dropped():
            halt.set()
            raise OSError("old connection")

        with patch.object(choices, "wait", after_worker), patch.object(choices, "spoken", return_value=(SOUND, True)):
            self.answers = [lambda: (halt.set() or 400, {})]
            with self.assertRaisesRegex(choices.No, "Stopped"):
                choices.hearing(want, halt)
            self.assertEqual(len(self.sent), 1)       # no second format or language
            self.sent.clear(); halt = threading.Event()
            self.answers = [(200, WAV), dropped]
            with self.assertRaisesRegex(choices.No, "Stopped"):
                choices.talking(want, halt)
            self.assertEqual(len(self.sent), 2)       # warm-up and sample, no retry
            self.answers = [(200, WAV), (200, WAV)]
            self.assertTrue(choices.talking(want, threading.Event())["wav"])

    def test_hush_during_stale_connection(self):
        sent, lines = [], []
        want = dict(address=ADDRESS, use="local", engine="server")
        # Drive the real queue one sentence at a time, with no audio player.
        with patch.object(speech.threading, "Thread"):
            voice = speech.LocalVoice(lambda *a: None, lambda **m: sent.append(m), want)
        voice.lines = Fake(put=lines.append, get=lambda: lines.pop(0))
        voice.start("")
        voice.put("Old sentence.", whole=True)
        def dropped():
            voice.hush()
            voice.put("Fresh sentence.", whole=True)
            voice.lines.put((None, "", False))
            raise OSError("old connection")
        self.answers = [(200, WAV), dropped, (200, WAV)]
        with patch.object(speech, "Engine", side_effect=AssertionError("unexpected Windows fallback")):
            voice.talk()
        self.assertEqual([json.loads(body)["input"] for _, body, _ in self.sent], ["Ready.", "Old sentence.", "Fresh sentence."])
        self.assertEqual([m.get("n") for m in sent if "wav" in m], [2])
        self.assertTrue(sent[0].get("stop"))

    def test_stop_waiting_for_another_request(self):
        halt = threading.Event()
        def busy(timeout):
            self.assertLessEqual(timeout, .05)
            halt.set()
            return False
        with patch.object(self.hear.way, "one", Fake(acquire=busy)), patch.object(self.hear.way, "cut") as cut:
            with self.assertRaisesRegex(OSError, "closed"):
                self.hear.way.ask("/models", halt=halt)
            cut.assert_not_called()
        self.assertFalse(self.sent)

    def test_key_boundary(self):
        for address in ("http://speech.example/v1", ADDRESS + "?query=1", "https://user@speech.example/v1"):
            self.assertIsNone(nearby.offers(address, KEY))
        self.opening = lambda: os.environ.pop(KEY)
        self.assertIsNone(nearby.offers(ADDRESS, KEY))
        self.assertFalse(self.sent)

    def test_key_echo_after_rotation(self):
        token = 'pretend-"key"'
        os.environ[KEY] = token
        def reply():
            os.environ[KEY] = "new-pretend-key"
            return 200, dict(data=[dict(id="echo: " + token)])
        self.answers = [reply]
        self.assertIsNone(nearby.offers(ADDRESS, KEY))
        self.assertEqual(self.sent[0][2], "Bearer " + token)

    def test_fallback_and_recovery(self):
        again = threading.Event()
        self.hear.spare = object
        self.hear.watch.tell = lambda text, bad: None if bad else again.set()
        self.answers = [(503, dict(error=PROMPT)), (200, dict(text="")), (200, dict(text="stop"))]
        with patch.object(self.hear.watch.end, "wait", side_effect=[False, True]):
            got = self.hear.write(SOUND, "en", lambda mine: "local", likely=self.names)
            self.assertEqual(got, "local")
            self.assertTrue(again.wait(2))
        self.assertNotIn(b'prompt', self.sent[1][1])     # the recovery probe gets no names
        rows, _ = self.hear.write(SOUND, "en", lambda mine: self.fail("still local"), likely=self.names)
        self.assertEqual(rows[0].text, "stop")
        self.assertIn(PROMPT.encode(), self.sent[2][1])
        self.assertIsNone(self.hear.mine)


if __name__ == "__main__":
    unittest.main()
