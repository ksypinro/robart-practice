"""A due date for a new task. Run these with: python3 -m unittest"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import todo

DATE = "2027-01-31"
MESSAGE = "A due date must be a real date like 2027-01-31"
WRONG_DATES = (
    "2027-02-30", "31.01.2027", "2027-1-31", "20270131", "tomorrow", "none", "", " 2027-01-31", "2027-01-31 ",
)


class DueTest(unittest.TestCase):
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

    def assert_refused(self, message, *words):
        before = self.file.read_bytes()
        result = self.run_program(*words)
        self.assertEqual((result.stdout, result.stderr, result.returncode), ("", message + "\n", 1))
        self.assertEqual(self.file.read_bytes(), before)

    def test_the_date_is_saved_and_shown(self):
        result = self.run_program("add", "Buy milk", "--due", DATE)
        self.assertEqual(
            (result.stdout, result.stderr, result.returncode), ("1. [ ] Buy milk (due 2027-01-31)\n", "", 0)
        )
        self.assertEqual(json.loads(self.file.read_text()), [{"text": "Buy milk", "done": False, "due": DATE}])

    def test_every_command_that_prints_tasks_shows_the_date(self):
        milk = "Buy milk (due 2027-01-31)"
        ada = "Call Ada (due 2026-05-01)"
        self.assertEqual(self.run_todo("add", "Buy milk", "--due", DATE), f"1. [ ] {milk}")
        self.assertEqual(self.run_todo("add", "Call Ada", "--due", "2026-05-01"), f"1. [ ] {milk}\n2. [ ] {ada}")
        self.assertEqual(self.run_todo("add", "Water plants"), f"1. [ ] {milk}\n2. [ ] {ada}\n3. [ ] Water plants")
        finished = f"2. [ ] {ada}\n3. [ ] Water plants\n1. [x] {milk}"
        self.assertEqual(self.run_todo("done", "1"), finished)
        self.assertEqual(self.run_todo("list"), finished)
        self.assertEqual(self.run_todo("find", "milk"), f"1. [x] {milk}")
        self.assertEqual(
            self.run_todo("edit", "3", "Water flowers"), f"2. [ ] {ada}\n3. [ ] Water flowers\n1. [x] {milk}"
        )
        self.assertEqual(self.run_todo("undo", "1"), f"1. [ ] {milk}\n2. [ ] {ada}\n3. [ ] Water flowers")
        self.assertEqual(self.run_todo("remove", "3"), f"1. [ ] {milk}\n2. [ ] {ada}")

    def test_edit_done_and_undo_keep_the_date(self):
        self.run_todo("add", "Buy milk", "--due", DATE)
        self.assertEqual(self.run_todo("edit", "1", "Buy bread"), "1. [ ] Buy bread (due 2027-01-31)")
        self.assertEqual(todo.load(self.file)[0]["due"], DATE)
        self.run_todo("done", "1")
        self.assertEqual(todo.load(self.file), [{"text": "Buy bread", "done": True, "due": DATE}])
        self.run_todo("undo", "1")
        self.assertEqual(todo.load(self.file), [{"text": "Buy bread", "done": False, "due": DATE}])

    def test_a_task_without_a_date_and_an_older_file_are_as_before(self):
        old = [{"text": "Call Ada", "done": False}]
        self.file.write_text(json.dumps(old))
        self.assertEqual(self.run_todo("list"), "1. [ ] Call Ada")
        self.assertEqual(self.run_todo("add", "Water plants"), "1. [ ] Call Ada\n2. [ ] Water plants")
        plain = [*old, {"text": "Water plants", "done": False}]
        self.assertEqual(self.file.read_text(), json.dumps(plain, indent=2))
        self.assertEqual(
            self.run_todo("add", "Buy milk", "--due", DATE),
            "1. [ ] Call Ada\n2. [ ] Water plants\n3. [ ] Buy milk (due 2027-01-31)",
        )
        self.assertEqual(todo.load(self.file)[:2], plain)

    def test_real_dates_are_accepted_also_in_the_past(self):
        for number, due in enumerate(("2027-01-31", "1999-12-31", "2028-02-29", "0001-01-01", "9999-12-31"), 1):
            with self.subTest(due=due):
                self.run_todo("add", f"Task {number}", "--due", due)
                self.assertEqual(todo.load(self.file)[-1]["due"], due)

    def test_anything_but_a_real_date_is_not_one(self):
        self.assertTrue(todo.is_date(DATE))
        for word in ("2027-02-29", "2027-13-01", "2027-00-10", "0000-01-01", "2027-W04-7", "27-01-31",
                     "2027-01-31\n", " 2027-01-31", "２０２７-01-31"):
            with self.subTest(word=word):
                self.assertFalse(todo.is_date(word))

    def test_wrong_endings_show_the_help_text_and_change_nothing(self):
        self.run_todo("add", "Call Ada", "--due", DATE)
        endings = (
            ["--due"], ["--due=2027-01-31"], ["--due", DATE, "x"], ["--due", "2027-02-30", "x"], ["--DUE", DATE],
        )
        for ending in endings:
            with self.subTest(ending=ending):
                self.assert_refused(todo.__doc__.strip(), "add", "Buy milk", *ending)

    def test_a_wrong_date_has_its_own_message_and_changes_nothing(self):
        backup = self.file.with_name("todo.json.bak")
        self.run_todo("add", "Call Ada")
        self.run_todo("add", "Water plants")  # so that there is a backup
        before = backup.read_bytes()
        for due in WRONG_DATES:
            with self.subTest(due=due):
                self.assert_refused(MESSAGE, "add", "Buy milk", "--due", due)
                self.assertEqual(backup.read_bytes(), before)

    def test_a_wrong_date_creates_no_file(self):
        for due in WRONG_DATES:
            with self.subTest(due=due):
                result = self.run_program("add", "Buy milk", "--due", due)
                self.assertEqual((result.stdout, result.stderr, result.returncode), ("", MESSAGE + "\n", 1))
                self.assertEqual(list(self.file.parent.iterdir()), [])

    def test_a_damaged_list_comes_before_a_wrong_date(self):
        self.file.write_text("not a list")
        self.assert_refused("todo.json is damaged. Move it away to start a new list",
                            "add", "Buy milk", "--due", "2027-02-30")

    def test_the_rules_for_the_text_stay_and_a_wrong_date_comes_first(self):
        self.run_todo("add", "Buy milk")
        self.assert_refused("A task needs some text", "add", " ", "--due", DATE)
        for due in (DATE, "2026-05-01"):
            self.assert_refused('"Buy milk" is already on the list', "add", " buy MILK ", "--due", due)
        for text in ("", " ", "Buy milk", "x" * 201):
            with self.subTest(text=text):
                self.assert_refused(MESSAGE, "add", text, "--due", "2027-02-30")

    def test_find_does_not_search_the_date(self):
        self.run_todo("add", "Buy milk", "--due", DATE)
        for word in ("2027", "due", DATE):
            with self.subTest(word=word):
                self.assertEqual(self.run_todo("find", word), "Nothing found")

    def test_the_help_text_and_the_readme_show_an_example(self):
        readme = Path(todo.__file__).resolve().parent / "README.md"
        lines = 'python3 todo.py add "Buy milk"\npython3 todo.py add "Buy milk" --due 2027-01-31\n'
        for text in (todo.__doc__, readme.read_text()):
            self.assertIn(lines, text)


if __name__ == "__main__":
    unittest.main()
