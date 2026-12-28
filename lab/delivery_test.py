"""Delivery checks and retries on in-memory pages. No browser, network, model or real key presses."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import pilot
import proof


def page(text, status="", label="Message", box=1):
    rows = [dict(id=box, role="Edit", label=label, value=text, focused=True),
            dict(id=2, role="Button", label="Send")]
    if status:
        rows.append(dict(id=3, role="Text", label=status))
    w = Fake(tap=True, at=dict(window_id=42), url="https://chat.invalid/", title="Chat", body=rows, rows={r["id"]: r for r in rows})
    w.read, w.cursor = lambda: w, lambda: rows[0]
    return w


def send(text, keys="", draft=False, label="Message"):
    step = dict(do="key", keys=keys) if keys else dict(do="click", id=2)
    return proof.Press(step, keys or "Send", page(text, label=label), [] if draft else [dict(do="set", id=1, value=text)])


class Delivery(unittest.TestCase):
    def check_thread(self, expected, source="/room/12", destination="/room/12", before="Message Room 12",
                     after="Message Room 12", box=1, echo="OK", working=True, old=""):
        previous = page("OK", old, label=before)
        current = page("", "Working..." if working else "", label=after, box=box)
        previous.url = source if "://" in source else previous.url + source.lstrip("/")
        current.url = destination if "://" in destination else current.url + destination.lstrip("/")
        if working:
            current.rows[4] = dict(id=4, role="Button", label="Stop generating")
            current.body.append(current.rows[4])
        if echo:
            current.body.append(dict(id=5, role="Text", label=echo))
        p = proof.Press(dict(do="click", id=2), "Send", previous, [dict(do="set", id=1, value="OK")])
        p.moved = lambda w: True
        job = Fake(window=current, pressed=p, guest=None, goal="Send OK", names={}, anew={}, check=lambda: None,
                   prior={1: pilot.looks(previous.rows[1])})
        clock = Fake(now=10.0)
        clock.perf_counter = lambda: clock.now
        def advance(seconds):
            clock.now += seconds
            self.assertLess(clock.now, 25)
        clock.sleep = advance
        with patch.object(pilot, "time", clock), patch.object(proof, "time", clock):
            missing = pilot.TerpPilot.shows(job, current, [dict(changed=1)])
        self.assertEqual(not missing, expected)
        self.assertEqual(p.answered, expected and working)
        self.assertEqual(p.unconfirmed(current), not expected)

    def test_thread_identity_survives_editor_replacement(self):
        for box in (1, 9):
            with self.subTest(box=box):
                self.check_thread(True, box=box)
                self.check_thread(False, box=box, after="Message Room 13")
                self.check_thread(False, box=box, destination="/room/13")
                self.check_thread(False, box=box, destination="/room/13", echo="", working=False)
        self.check_thread(False, destination="https://other.invalid/room/12")

    def test_first_thread_needs_a_receipt(self):
        first = dict(source="/chat/new?a", destination="/chat/1?a", before="Message", after="Reply", box=9)
        self.check_thread(True, **first)
        self.check_thread(False, **first, echo="", working=False)
        self.check_thread(False, **dict(first, destination="/account/1?a"))

    def test_first_gemini_prompt_needs_a_new_reply_in_the_same_app(self):
        app = "https://gemini.google.com/app"
        first = dict(source=app, destination=app + "/abc123", before="Message", after="Reply", box=9)
        self.check_thread(True, **first)
        self.check_thread(False, **first, echo="")
        self.check_thread(False, **first, working=False)
        self.check_thread(False, **dict(first, source=app + "/someone_else"))
        for other in (app + "/new", app + "/abc/more", app + "/id?q=old", app + "/id#old",
                      "https://other.invalid/app/abc", "https://gemini.google.com.fake/app/abc"):
            with self.subTest(other=other):
                self.check_thread(False, **dict(first, destination=other))
        fake = "https://other.invalid/app"
        self.check_thread(False, **dict(first, source=fake, destination=fake + "/abc"))

    def test_receipt_explains_only_one_copy_of_a_status_like_message(self):
        for draft in ("Please wait", "One moment", "Working..."):
            with self.subTest(draft=draft):
                p, w = send(draft), page("", draft)
                self.assertTrue(p.busy(w))             # by itself this could be the page
                w.body.append(dict(id=5, role="Text", label="Delivered"))
                self.assertFalse(p.busy(w))
                self.assertFalse(p.pending)
                w.body.append(dict(id=6, role="Text", label=draft))
                self.assertTrue(p.busy(w))
                self.assertTrue(p.pending)
        for status in ("Queued", "Sending...", "Uploading..."):
            p, w = send(status), page("", status)
            w.body.append(dict(id=5, role="Text", label="Delivered"))
            self.assertTrue(p.busy(w))
            self.assertTrue(p.pending)

    def test_literal_wait_and_a_real_wait_during_an_answer(self):
        p, w = send("Please wait", "enter"), page("", "Working...")
        w.rows[4] = dict(id=4, role="Button", label="Stop generating")
        w.body.extend([w.rows[4], dict(id=5, role="Text", label="Please wait")])
        self.assertTrue(p.sent(w))
        w.body.append(dict(id=6, role="Text", label="Please wait"))
        self.assertFalse(p.sent(w))
        w.body.pop()
        w.body[-1]["role"] = "StatusBar"
        self.assertFalse(p.sent(w))

    def test_short_echo_must_be_new_and_standalone(self):
        self.check_thread(False, echo="Your connection is OK")
        self.check_thread(False, echo="Your connection is OK", working=False)
        self.check_thread(False, old="OK")
        self.check_thread(True, echo="  ok  ")

    def test_pending_outlives_wait(self):
        for text, keys, draft in (("OK", "", False), ("hello", "ctrl+enter", False), ("hello", "", True), ("OK", "enter", True)):
            with self.subTest(text=text, keys=keys, draft=draft):
                p, queued = send(text, keys, draft), page("", "Queued")
                self.assertTrue(p.clears(dict(changed=1)))
                self.assertTrue(p.busy(queued))
                p.slow -= 11
                self.assertFalse(p.busy(queued))
                self.assertTrue(p.pending)
                self.assertFalse(p.arrived(queued))
                self.assertFalse(p.busy(page("", "Sent")))
                self.assertFalse(p.pending)

    def test_confirmed_reply_with_and_without_queue(self):
        p, w = send("OK", "ctrl+enter"), page("", "Working...")
        w.rows[4] = dict(id=4, role="Button", label="Stop generating")
        w.body.extend([w.rows[4], dict(id=5, role="Text", label="OK")])
        self.assertTrue(p.sent(w))
        self.assertFalse(p.arrived(w))
        p.since -= p.GRACE
        self.assertTrue(p.arrived(w))
        w.body.append(dict(id=6, role="Text", label="Queued"))
        self.assertFalse(p.arrived(w))
        self.assertTrue(p.busy(w))
        self.assertTrue(p.pending)

    def test_restore_during_grace(self):
        for restored in (False, True):
            with self.subTest(restored=restored):
                p, w = send("OK"), page("")
                p.moved = lambda w: True
                clock = Fake(now=10.0)
                clock.perf_counter = lambda: clock.now
                def advance(seconds):
                    clock.now += seconds
                    self.assertLess(clock.now, 15)
                    if restored and clock.now >= 10.8:
                        w.rows[1]["value"] = "OK"
                        w.body.append(dict(id=3, role="Text", label="Failed to send message."))
                clock.sleep = advance
                job = Fake(window=w, pressed=p, guest=None, goal="Send OK", names={}, anew={}, check=lambda: None,
                           prior={1: pilot.looks(p.rows[1])})
                with patch.object(pilot, "time", clock), patch.object(proof, "time", clock):
                    missing = pilot.TerpPilot.shows(job, w, [dict(changed=1)])
                self.assertEqual(bool(missing), restored)
                if restored:
                    self.assertIn("Failed to send", job.no)
                else:
                    self.assertGreaterEqual(clock.now - 10, p.GRACE)

    def test_retry_uses_the_original_box(self):
        for keys in ("", "ctrl+enter"):
            p = send("OK", keys)
            p.open = True
            for step in (dict(do="set", id=1, value="OK"), dict(do="set", id=1, value="OK", add=True),
                         dict(do="type", text="OK"), dict(do="key", keys="ctrl+enter")):
                with self.subTest(keys=keys, step=step):
                    self.assertTrue(p.again(step, None, page("")))
                    self.assertFalse(p.again(step, None, page("", "Failed to send message.")))
            self.assertTrue(p.again(dict(do="type", text="OK"), None, page("", box=9)))
            unknown = page("")
            unknown.cursor = lambda: None
            self.assertTrue(p.again(dict(do="type", text="OK"), None, unknown))
            self.assertFalse(p.again(dict(do="type", text="different"), None, page("")))
            self.assertFalse(p.again(dict(do="type", text="OK"), None, page("", box=9, label="Other")))

    def test_unresolved_keyboard_send_cannot_retry_by_click(self):
        click = dict(do="click", id=2)
        for keys in ("enter", "ctrl+enter"):
            p = send("OK", keys, draft=True)
            p.open = True
            for text, box in (("OK", 1), ("OK", 9), ("", 1)):
                with self.subTest(keys=keys, text=text, box=box):
                    w = page(text, "Queued", box=box)
                    p.busy(w)
                    self.assertTrue(p.pending)
                    self.assertTrue(p.again(click, w.rows[2], w))
            for w in (page("OK", "Failed to send message."), page("Another draft"), page("OK", label="Other")):
                self.assertFalse(p.again(click, w.rows[2], w))
            other = page("OK")
            other.rows[2]["label"] = "Cancel"
            self.assertFalse(p.again(click, other.rows[2], other))
            first = send("OK")
            first.open = True
            self.assertTrue(first.again(dict(do="key", keys=keys), None, page("OK", "Queued")))

    def test_search_and_editing_are_not_delivery(self):
        for p in (send("OK", "enter", label="Search messages"), send("hello", "ctrl+s"), send("hello", "shift+enter")):
            self.assertFalse(p.sends())
            self.assertFalse(p.busy(page("", "Queued")))


if __name__ == "__main__":
    unittest.main()
