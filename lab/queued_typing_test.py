"""Count typing against the cursor at dispatch, including steps queued behind Tab."""
import unittest

from horizon_test import pilot, planner, rig


class QueuedTyping(unittest.TestCase):
    def run_tab(self, destination, *, repeat=False, redraw=False):
        w = rig.Page(dict(role="Edit", label="First", focused=True),
                     dict(role="Edit", label="Second"), url="https://practice.invalid/form")
        focus = 1

        def tab(keys):
            nonlocal focus
            self.assertEqual(keys.lower(), "tab")
            focus = destination   # the last read still shows First until read() runs

        def read():
            for i, row in w.rows.items():
                row["focused"] = i == focus
            return w

        def write(text, lines):
            w.did.append((focus, text))
            if focus:
                w.rows[focus]["value"] += text

        def stir():
            if redraw and w.rows[2]["focused"]:
                def replaced():
                    w.rows[2] = dict(w.rows[2], value="Someone else's edit")
                    return w.rows[2]
                w.cursor = replaced

        def plan(prompt):
            if len(p.brain.prompts) == 1:
                return [dict(do="type", text="OK"), dict(do="key", keys="Tab"),
                        *[dict(do="type", text="OK") for _ in range(2 if repeat else 1)], dict(do="look")]
            return [dict(do="done", expect=[dict(id=i, value="OK") for i in (1, 2)])]

        w.read, w.key, w.write, w.stir = read, tab, write, stir
        p, desktop = planner(w, plan)
        p.brain.max_calls = 2
        result = p.run("Type OK once in each field.", w, pilot.LOCAL_TURNS, desktop)
        return w.did, result

    def test_identical_text_in_distinct_fields(self):
        sent, result = self.run_tab(2)
        self.assertEqual(sent, [(1, "OK"), (2, "OK")], result)

    def test_tab_did_not_move_or_second_field_repeated(self):
        for destination, repeat in ((1, False), (2, True)):
            with self.subTest(destination=destination):
                sent, result = self.run_tab(destination, repeat=repeat)
                self.assertEqual(sent, [(i, "OK") for i in range(1, destination + 1)], result)
                self.assertEqual(result["status"], "ask", result)

    def test_no_destination_after_tab(self):
        sent, result = self.run_tab(None)
        self.assertEqual(sent, [(1, "OK")], result)

    def test_focus_read_replaced_the_row(self):
        sent, result = self.run_tab(2, redraw=True)
        self.assertEqual(sent, [(1, "OK")], result)
        self.assertEqual(result["status"], "ask", result)


if __name__ == "__main__":
    unittest.main()
