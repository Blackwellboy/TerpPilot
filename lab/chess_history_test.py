"""Only synthetic board labels. No desktop, files, planner or account."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from chess_history import history


class ChessHistory(unittest.TestCase):
    def test_compact_separate_and_overlapping_labels(self):
        expected = "1.e4 e5 2.Nf3 Nc6"
        for lines in [
            ["Your turn", "1. e4 e5 2. Nf3 Nc6", "Move 3", "05:00"],
            ["1.e4 1...e5 2.Nf3", "2... Nc6"],
            ["1.e4! e5?!\n2.Nf3 Nc6", "2. Nf3 Nc6", "1. e4 e5"],
            ["2.Nf3 Nc6", "1.e4 e5"],
            ["1.", "e4", "e5", "2.", "Nf3", "2...", "Nc6"],
            ["1", "e4", "e5", "2", "Nf3", "Nc6"],
            ["1.", "e4", "e5", "2.", "Nf3", "Nc6"] * 2,
            ["1.e4 e5", "", "2.Nf3 Nc6"],
            ["1.e4 e5", "2.", "Nf3", "Nc6"],
        ]:
            with self.subTest(lines=lines):
                self.assertEqual(history(iter(lines)), expected)
        self.assertEqual(history(["1. d4 d5 2.c4"]), "1.d4 d5 2.c4")

    def test_notation_only(self):
        # Syntax, not a claim that the moves form a legal game.
        score = "1.O-O O-O-O 2.R1e2 Nbd7 3.cxd8=Q+ Qxd8 4.Qh4#"
        self.assertEqual(history(["Private message", score, "Do something else"]), score)
        self.assertEqual(history(["1.f3 e5 2.g4 Qh4#"]), "1.f3 e5 2.g4 Qh4#")

    def test_pgn_end_markers_and_finished_boards(self):
        for score in ("1-0", "0-1", "1/2-1/2", "½-½", "1–0", "0−1", "Score: ½–½", "White won", "Game drawn",
                      "Draw", "Drawn", "It is a draw", "Draw by repetition", "Stalemate", "Game over"):
            with self.subTest(score=score):
                self.assertIsNone(history(["1.e4 e5", score]))
                self.assertIsNone(history([score, "1.", "e4", "e5"]))
        for labels in (["1.e4 e5 *"], ["1.e4 e5", "*"], ["1.", "e4", "e5 *"]):
            self.assertEqual(history(labels), "1.e4 e5")
        self.assertIsNone(history(["1.e4 e5 *", "2.Nf3"]))

    def test_late_clipping_or_separate_reads_of_different_lengths(self):
        for tail in ("…", "...", "2…", "2… Nc6", "Nf", "Nf…", "0-0", "g1f3…"):
            with self.subTest(tail=tail):
                self.assertIsNone(history(["1.e4 e5", tail]))
        for earlier, later in (("1.e4 e5", "1.e4 e5 2.Nf3"), ("1.e4 e5", "1.e4")):
            self.assertIsNone(history([earlier, "Other game", later]))
        self.assertIsNone(history(["1.", "e4", "e5", "1.", "e4"]))
        self.assertEqual(history(["1.e4 e5", "History", "1.", "e4", "e5"]), "1.e4 e5")

    def test_only_an_ordered_stream_of_labels(self):
        for bogus in (None, 1, {"1.e4": "private"}, {"1.e4"}, [b"1.e4"]):
            self.assertIsNone(history(bogus))
        self.assertEqual(history(["Private chat: 2.Nf3", "1.e4 e5", "Email: private@example.invalid"]), "1.e4 e5")

    def test_never_splice_games_or_discard_an_unreadable_turn(self):
        for lines in [
            [], ["Your turn"], ["2.Nf3 Nc6"], ["1... e5"], ["1.e4", "2.Nf3 Nc6"],
            ["1.e4 e5", "2.Nf3 Nc6", "1.d4 d5 2.Nf3 Nc6"],
            ["1.e4 e5", "Previous game", "2.Nf3 Nc6"],
            ["1.e4 e5", "Move 4"], ["1.e4 e5", "2."], ["1.e4 e5", "2. Nf3 Nc6…"],
            ["1.e4 e5", "2. Nf3 Nc6 private chat"], ["1.e4 e5", "2 Nf3 Nc6"],
            ["1. e4 e5 1. e4 e5"], ["1.e4 e5 2...Nc6"], ["1...e4 e5"],
            ["1.e4# e5"], ["1.e4 e5#", "2.Nf3"], ["1.e2e4 e7e5"], ["e2e4", "e7e5"],
            ["1.e4 e5", "g1f3"], ["1. e4 e5", "Nf3 Nc6"], ["1. e4 e5", "2... 0-0"],
            ["1", "e4"], ["1", "e4", "e5"], ["1.", "e4", "e5", "f6"],
            ["1.", "e4", "private", "e5"], ["1.", "e4", "e5 private"],
            ["1.", "e4", "1...", "e5", "Nf3"],
            ["1.", "e4", "e5", "a1"], ["1.", "e4", "2.", "Nf3", "1...", "e5"],
        ]:
            with self.subTest(lines=lines):
                self.assertIsNone(history(lines))

    def test_limits_reject_instead_of_returning_a_prefix(self):
        turns = [f"{n}.Nf3 Nc6" for n in range(1, 257)]
        score = " ".join(turns)
        self.assertEqual(history([score] + turns), score)
        self.assertIsNone(history(turns + ["257.Bb5 a6"]))
        self.assertIsNone(history([score + " " * 8192]))
        self.assertIsNone(history([score] * 16))
        self.assertIsNone(history([score, None]))
        self.assertIsNone(history(score))

        def too_many():
            for _ in range(1025):
                yield "1.e4"
            self.fail("read past the label limit")
        self.assertIsNone(history(too_many()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
