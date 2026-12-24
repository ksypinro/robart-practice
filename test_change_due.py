"""Changing or removing the due date of a task with due. Run these with: python3 -m unittest"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import todo

README = Path(todo.__file__).resolve().parent / "README.md"
HELP = todo.__doc__.strip() + "\n"
LINES = "python3 todo.py due 1 2027-02-01\npython3 todo.py due 1 none\n"
DATE = "2027-02-01"


class ChangeDueTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "todo.json"

    def run_todo(self, *words):
        return todo.main(list(words), self.file)

    def run_program(self, *words):
        """Run the real program in the folder of the list, as a person would."""
        return subprocess.run(
            [sys.executable, str(Path(todo.__file__).resolve()), *words],
            cwd=self.file.parent, capture_output=True, text=True,
            env={**os.environ, "TODO_FILE": ""},  # never the list that the person running the tests has chosen
        )

    def write(self, *tasks):
        self.file.write_text(json.dumps(tasks))  # not laid out as the program saves it
        os.utime(self.file, (0, 0))  # long ago, so that writing the file again can't go unnoticed

    def state(self):
        return self.file.read_bytes(), self.file.stat().st_mtime_ns

    def assert_run(self, words, stdout, stderr="", code=0):
        result = self.run_program(*words)
        self.assertEqual((result.stdout, result.stderr, result.returncode), (stdout, stderr, code))

    def assert_refused(self, message, *words):
        before = self.state()
        self.assert_run(words, "", message, 1)
        self.assertEqual(self.state(), before)

    def test_the_date_is_saved_and_the_whole_list_printed(self):
        for old in ({}, {"due": "2026-05-01"}):
            with self.subTest(old=old):
                self.write({"text": "Buy milk", "done": False, **old}, {"text": "Call Ada", "done": False})
                self.assert_run(["due", "1", DATE], "1. [ ] Buy milk (due 2027-02-01)\n2. [ ] Call Ada\n")
                self.assertEqual(
                    todo.load(self.file),
                    [{"text": "Buy milk", "done": False, "due": DATE}, {"text": "Call Ada", "done": False}],
                )

    def test_none_removes_the_date(self):
        self.write({"text": "Buy milk", "done": False, "due": DATE}, {"text": "Call Ada", "done": False, "due": DATE})
        self.assert_run(["due", "1", "none"], "1. [ ] Buy milk\n2. [ ] Call Ada (due 2027-02-01)\n")
        self.assertEqual(
            todo.load(self.file),
            [{"text": "Buy milk", "done": False}, {"text": "Call Ada", "done": False, "due": DATE}],
        )

    def test_the_number_is_the_one_that_list_shows_and_the_rest_of_the_task_stays(self):
        first = {"text": "Buy milk", "done": True, "important": True}
        second = {"text": "Call Ada", "done": False}
        self.write(first, second)
        self.assertEqual(self.run_todo("list"), "2. [ ] Call Ada\n1. [x] ! Buy milk")
        self.assertEqual(
            self.run_todo("due", "1", DATE), "2. [ ] Call Ada\n1. [x] ! Buy milk (due 2027-02-01)"
        )
        self.assertEqual(todo.load(self.file), [{**first, "due": DATE}, second])
        self.assertEqual(self.run_todo("due", "1", "none"), "2. [ ] Call Ada\n1. [x] ! Buy milk")
        self.assertEqual(todo.load(self.file), [first, second])

    def test_real_dates_are_accepted_also_in_the_past(self):
        self.write({"text": "Buy milk", "done": False})
        for due in ("1999-12-31", "2028-02-29", "0001-01-01", "9999-12-31"):
            with self.subTest(due=due):
                self.assertEqual(self.run_todo("due", "1", due), f"1. [ ] Buy milk (due {due})")
                self.assertEqual(todo.load(self.file)[0]["due"], due)

    def test_no_change_is_not_a_mistake(self):
        for task, word, printed in (
            ({"text": "Buy milk", "done": False, "due": DATE}, DATE, "1. [ ] Buy milk (due 2027-02-01)\n"),
            ({"text": "Buy milk", "done": False}, "none", "1. [ ] Buy milk\n"),
        ):
            with self.subTest(word=word):
                self.write(task)
                before = self.state()
                self.assert_run(["due", "1", word], printed)
                self.assertEqual(self.state(), before)

    def test_a_number_that_is_not_on_the_list_is_explained(self):
        self.write({"text": "Buy milk", "done": False, "due": "2026-05-01"})
        for number in ("9", "2", "0"):
            for word in (DATE, "none"):
                with self.subTest(number=number, word=word):
                    self.assert_refused(f"There is no task {number}\n", "due", number, word)

    def test_anything_else_shows_the_help_text(self):
        self.assertIn(LINES, HELP)  # the help text that knows about due
        self.write({"text": "Buy milk", "done": False, "due": "2026-05-01"})
        for words in (
            [], ["1"], [DATE], ["none"], ["1", DATE, "x"], ["1", "none", "x"], ["1", "2", DATE],
            ["x", DATE], ["-1", DATE], ["1.5", "none"], ["", DATE], ["²", DATE], [DATE, "1"],
            ["1", "2027-02-30"], ["1", "01.02.2027"], ["1", "2027-2-1"], ["1", "tomorrow"], ["1", ""],
            ["1", "None"], ["1", "NONE"], ["1", "--due"],
        ):
            with self.subTest(words=words):
                self.assert_refused(HELP, "due", *words)

    def test_a_wrong_date_comes_before_a_wrong_number(self):
        self.assertIn(LINES, HELP)  # the help text that knows about due
        self.write({"text": "Buy milk", "done": False})
        for word in ("2027-02-30", "None"):
            with self.subTest(word=word):
                self.assert_refused(HELP, "due", "9", word)

    def test_the_help_text_has_the_two_new_lines(self):
        self.assertIn(LINES, todo.__doc__)

    def test_the_readme_has_the_two_new_lines(self):
        first_block = README.read_text().split("```bash\n")[1].split("```")[0]
        self.assertIn(LINES, first_block)

    def test_edit_does_not_change_the_date(self):
        self.write({"text": "Buy milk", "done": False, "due": "2026-05-01"})
        self.assertEqual(self.run_todo("edit", "1", DATE), "1. [ ] 2027-02-01 (due 2026-05-01)")


if __name__ == "__main__":
    unittest.main()
