"""A Retry dialog must still refer to the editor text checked before Save.

    python lab/save_retry_freshness_test.py

Only synthetic window readings; no window is opened or pressed.
"""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import saves


class RetryFreshness(unittest.TestCase):
    def setUp(self):
        self.save = saves.Save.__new__(saves.Save)
        self.save.file = None
        self.save.top = 1
        self.save.text = "The reviewed document"
        self.save.box = (2, "The file is in use.", ["Retry", "Cancel"])
        self.dialog = (self.save.box[1], self.save.box[2])

    def still(self, text, dialog=None):
        with patch.object(saves.native, "u", SimpleNamespace(IsWindow=lambda _: True)), \
                patch.object(saves.native, "message", return_value=self.dialog if dialog is None else dialog), \
                patch.object(saves, "written", return_value=text):
            return self.save.still(boxed=True)

    def test_unchanged_document_and_dialog_can_retry(self):
        self.assertTrue(self.still(self.save.text))

    def test_document_edited_while_retry_dialog_waits_is_not_retried(self):
        self.assertFalse(self.still("The document after another edit"))

    def test_unreadable_document_cannot_reuse_earlier_text(self):
        self.assertFalse(self.still(None))

    def test_new_dialog_cannot_reuse_earlier_decision(self):
        self.assertFalse(self.still(self.save.text, ("Save under another name?", ["Save", "Cancel"])))


if __name__ == "__main__":
    unittest.main()
