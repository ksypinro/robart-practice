"""Move the due date of a task later. Run these with: python3 -m unittest"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import todo

TASKS = [{"text": "Buy milk", "done": False, "due": "2027-01-31"}, {"text": "Call Ada", "done": False}]
TOO_LATE = "The new due date is too late"


class PostponeTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "todo.json"
        self.backup = self.file.with_name("todo.json.bak")

    def write(self, tasks):
        self.file.write_text(json.dumps(tasks))

    def run_todo(self, *words):
        return todo.main(list(words), self.file)

    def run_program(self, *words):
        """Run the real program in the folder of the list, as a person would."""
        return subprocess.run(
            [sys.executable, str(Path(todo.__file__).resolve()), *words],
            cwd=self.file.parent, capture_output=True, text=True,
            env={**os.environ, "TODO_FILE": ""},  # never the list that the person running the tests has chosen
        )

    def files(self):
        return {path.name: path.read_bytes() for path in self.file.parent.iterdir()}

    def assert_refused(self, message, *words):
        before = self.files()
        result = self.run_program(*words)
        self.assertEqual((result.stdout, result.stderr, result.returncode), ("", message + "\n", 1))
        self.assertEqual(self.files(), before)

    def test_the_new_date_is_saved_and_the_whole_list_printed(self):
        self.write(TASKS)
        result = self.run_program("postpone", "1", "7")
        self.assertEqual(
            (result.stdout, result.stderr, result.returncode),
            ("1. [ ] Buy milk (due 2027-02-07)\n2. [ ] Call Ada\n", "", 0),
        )
        self.assertEqual(todo.load(self.file), [{**TASKS[0], "due": "2027-02-07"}, TASKS[1]])

    def test_days_are_counted_on_the_calendar_from_the_due_date(self):
        cases = (
            ("2028-02-28", "1", "2028-02-29"), ("2027-02-28", "1", "2027-03-01"), ("2027-12-31", "1", "2028-01-01"),
            ("1999-12-31", "1", "2000-01-01"), ("2027-01-31", "007", "2027-02-07"),
            ("9999-12-30", "1", "9999-12-31"), ("0001-01-01", "3652058", "9999-12-31"),
        )
        for old, days, new in cases:
            with self.subTest(old=old, days=days):
                self.write([{"text": "Buy milk", "done": False, "due": old}])
                self.assertEqual(self.run_todo("postpone", "1", days), f"1. [ ] Buy milk (due {new})")

    def test_the_number_is_the_one_that_list_shows(self):
        self.write([{"text": "Done", "done": True, "due": "2027-01-01"}, TASKS[0]])
        self.assertEqual(
            self.run_todo("postpone", "2", "1"), "2. [ ] Buy milk (due 2027-02-01)\n1. [x] Done (due 2027-01-01)"
        )

    def test_only_the_due_date_changes_for_open_and_finished_tasks(self):
        for done in (False, True):
            with self.subTest(done=done):
                task = {"text": "Buy milk #home", "done": done, "due": "2027-01-31", "important": True}
                tasks = [TASKS[1], task, {**TASKS[0], "text": "Water plants"}]
                self.write(tasks)
                self.run_todo("postpone", "2", "7")
                self.assertEqual(todo.load(self.file), [tasks[0], {**task, "due": "2027-02-07"}, tasks[2]])

    def test_the_old_list_becomes_the_backup_and_restore_brings_the_date_back(self):
        self.write(TASKS)
        before = self.file.read_bytes()
        self.run_todo("postpone", "1", "7")
        self.assertEqual(self.backup.read_bytes(), before)
        self.run_todo("restore")
        self.assertEqual(todo.load(self.file), TASKS)

    def test_a_task_without_a_real_due_date_is_refused(self):
        for extra in ({}, {"due": "2027-02-30"}, {"due": "31.01.2027"}, {"due": "20270131"}, {"due": ""},
                      {"due": None}, {"due": 20270131}):
            with self.subTest(extra=extra):
                self.write([TASKS[0], {"text": "Call Ada", "done": False, **extra}])
                self.assert_refused("Task 2 has no due date", "postpone", "2", "1")

    def test_a_number_that_is_not_on_the_list_is_refused(self):
        self.assert_refused("There is no task 9", "postpone", "9", "1")  # without a list file
        self.assertEqual(self.files(), {})
        self.write(TASKS)
        for number in ("0", "3", "9", "99999999999", "9" * 5000):
            with self.subTest(number=number[:20]):
                self.assert_refused(f"There is no task {number}", "postpone", number, "1")

    def test_a_date_after_the_year_9999_is_refused(self):
        for old, days in (("9999-12-31", "1"), ("2027-01-31", "3000000"), ("0001-01-01", "3652059"),
                          ("2027-01-31", "99999999999"), ("2027-01-31", "9" * 5000)):
            with self.subTest(old=old, days=days[:20]):
                self.write([{"text": "Buy milk", "done": False, "due": old}])
                self.assert_refused(TOO_LATE, "postpone", "1", days)

    def test_anything_but_two_numbers_and_days_above_0_shows_the_help_text(self):
        self.write(TASKS)
        endings = (
            [], ["1"], ["x", "7"], ["1", "x"], ["1", "0"], ["1", "000"], ["1", "-7"], ["1", "+7"], ["1", "1.5"],
            ["1", "7", "7"], ["-1", "7"], ["1", ""], ["", "7"], ["1", " 7"], ["1", "7\n"], ["1", "1_0"],
            ["１", "7"], ["1", "７"], ["9", "0"], ["2", "0"],
        )
        for ending in endings:
            with self.subTest(ending=ending):
                self.assert_refused(todo.__doc__.strip(), "postpone", *ending)
        # the same command with two good numbers works, so it is not refused only for being unknown
        self.assertIn("(due 2027-02-01)", self.run_todo("postpone", "1", "1"))

    def test_the_first_mistake_is_printed_and_no_file_changes(self):
        self.write(TASKS)
        self.run_todo("done", "2")  # so that there is a backup
        self.assert_refused(todo.__doc__.strip(), "postpone", "9", "0")
        self.assert_refused("There is no task 9", "postpone", "9", "99999999999")
        self.assert_refused("Task 2 has no due date", "postpone", "2", "99999999999")
        self.assert_refused(TOO_LATE, "postpone", "1", "99999999999")

    def test_the_help_text_and_the_readme_show_an_example(self):
        readme = (Path(todo.__file__).resolve().parent / "README.md").read_text()
        line = "python3 todo.py postpone 1 7"
        self.assertIn(line, todo.__doc__.splitlines())
        self.assertIn(line, readme.split("```")[1].splitlines())

    def test_the_readme_explains_postpone(self):
        readme = (Path(todo.__file__).resolve().parent / "README.md").read_text()
        self.assertIn(
            "\n\n`postpone` moves the due date of a task later by a number of days, counted from its current due date."
            " A task without a due date can't be postponed.\n\n",
            readme,
        )

    def test_what_is_left_out_of_this_change_shows_the_help_text(self):
        self.write(TASKS)
        for ending in (["1"], ["1", "-1"], ["all", "1"], ["overdue", "1"], ["1", "2", "7"], ["1", "1w"],
                       ["1", "week"], ["1", "tomorrow"]):
            with self.subTest(ending=ending):
                self.assert_refused(todo.__doc__.strip(), "postpone", *ending)
        # the same command with two good numbers works, so it is not refused only for being unknown
        self.assertIn("(due 2027-02-01)", self.run_todo("postpone", "1", "1"))


if __name__ == "__main__":
    unittest.main()
