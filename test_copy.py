"""Copying a finished task as a new open task with copy. Run these with: python3 -m unittest"""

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
LINE = "python3 todo.py copy 1"
PARAGRAPH = (
    "`copy` adds the text of a finished task as a new open task, without its star and due date. "
    "The text follows the same rules as with `add`."
)


def task(text, done=False, **more):
    return {"text": text, "done": done, **more}


class CopyTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "todo.json"

    def fill(self, *tasks):
        self.file.write_text(json.dumps(tasks))  # not laid out as the program saves it

    def saved(self):
        return json.loads(self.file.read_text())

    def run_program(self, *words):
        """Run the real program in the folder of the list, as a person would."""
        return subprocess.run(
            [sys.executable, str(Path(todo.__file__).resolve()), *words],
            cwd=self.file.parent, capture_output=True, text=True,
            env={**os.environ, "TODO_FILE": ""},  # never the list that the person running the tests has chosen
        )

    def state(self):
        """Every file in the folder of the list, with its content and the time it was written."""
        return {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.file.parent.iterdir()}

    def assert_copied(self, number, printed):
        result = self.run_program("copy", number)
        self.assertEqual((result.stdout, result.stderr, result.returncode), (printed, "", 0))

    def assert_refused(self, message, *words):
        """Run copy, and check that it explains the mistake on stderr and leaves every file as it is."""
        os.utime(self.file, (0, 0))  # long ago, so that writing the file again can't go unnoticed
        before = self.state()
        result = self.run_program("copy", *words)
        self.assertEqual((result.stdout, result.stderr, result.returncode), ("", message + "\n", 1))
        self.assertEqual(self.state(), before)

    def test_a_finished_task_is_added_at_the_end_and_stays_as_it_is(self):
        first = task("Buy milk", True, important=True, due="2027-01-31")
        self.fill(first, task("Call Ada"))
        self.assertEqual(self.run_program("copy", "1").returncode, 0)
        self.assertEqual(self.saved(), [first, task("Call Ada"), task("Buy milk")])

    def test_the_number_is_the_one_that_list_shows(self):
        self.fill(task("Call Ada"), task("Buy milk", True))  # list shows 1, then 2
        self.assert_copied("2", "1. [ ] Call Ada\n3. [ ] Buy milk\n2. [x] Buy milk\n")

    def test_the_whole_list_is_printed(self):
        self.fill(task("Buy milk", True), task("Call Ada"))
        self.assert_copied("1", "2. [ ] Call Ada\n3. [ ] Buy milk\n1. [x] Buy milk\n")

    def test_the_tags_are_copied_but_not_the_star_or_the_due_date(self):
        self.fill(task("Buy milk #home #Shop", True, important=True, due="2027-01-31"))
        self.assert_copied("1", "2. [ ] Buy milk #home #Shop\n1. [x] ! Buy milk #home #Shop (due 2027-01-31)\n")
        self.assertEqual(self.saved()[1], task("Buy milk #home #Shop"))

    def test_an_open_task_is_not_copied(self):
        for text in ("Buy milk", "", "x" * 201):  # the text is not looked at
            with self.subTest(text=text):
                self.fill(task(text), task("Call Ada", True))
                self.assert_refused("Task 1 is not finished", "1")

    def test_a_missing_task_is_explained_with_the_number_that_was_typed(self):
        self.fill(task("Buy milk", True))
        for number in ("9", "2", "0", "09"):
            with self.subTest(number=number):
                self.assert_refused(f"There is no task {number}", number)

    def test_copying_twice_in_a_row_is_refused(self):
        self.fill(task("Buy milk", True))
        self.assertEqual(self.run_program("copy", "1").returncode, 0)
        self.assert_refused('"Buy milk" is already on the list', "1")

    def test_the_text_follows_the_rules_of_add(self):
        for tasks, message in (
            ([task("Buy milk", True), task("BUY MILK")], '"BUY MILK" is already on the list'),
            ([task("x" * 201, True)], "A task can have at most 200 characters"),
            ([task("   ", True)], "A task needs some text"),
        ):
            with self.subTest(message=message):
                self.fill(*tasks)
                self.assert_refused(message, "1")

    def test_spaces_around_the_text_are_removed_and_200_characters_are_allowed(self):
        self.fill(task("  " + "x" * 200 + "  ", True))
        self.assert_copied("1", f"2. [ ] {'x' * 200}\n1. [x]   {'x' * 200}  \n")

    def test_anything_but_one_number_shows_the_help_text(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about copy
        self.fill(task("Buy milk", True), task("Call Ada", True))
        for words in ([], ["x"], ["1", "2"], ["all"], ["-1"], [""], ["²"], ["1", "Buy bread"], ["1", "--due", "2027-01-31"]):
            with self.subTest(words=words):
                self.assert_refused(HELP.rstrip("\n"), *words)

    def test_the_help_text_has_the_new_line(self):
        self.assertIn(LINE, todo.__doc__.strip().splitlines())

    def test_the_readme_has_the_new_line(self):
        first_block = README.read_text().split("```bash\n")[1].split("```")[0]
        self.assertIn(LINE, first_block.splitlines())

    def test_the_readme_has_the_new_paragraph_below_the_first_block(self):
        after_block = README.read_text().split("```bash\n", 1)[1].split("```", 1)[1]
        self.assertIn(PARAGRAPH, after_block.split("\n\n"))


if __name__ == "__main__":
    unittest.main()
