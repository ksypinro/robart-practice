"""Removing a task from the list. Run these with: python3 -m unittest"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import todo


class RemoveTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "todo.json"
        for text in ("Buy milk", "Call Ada", "Water plants"):
            self.run_todo("add", text)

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
        """Every file in the folder of the list, with what is in it."""
        return {path.name: path.read_bytes() for path in self.file.parent.iterdir()}

    def test_several_tasks_are_deleted_and_the_list_is_printed_once(self):
        result = self.run_program("remove", "1", "3")
        self.assertEqual((result.stdout, result.stderr, result.returncode), ("1. [ ] Call Ada\n", "", 0))
        self.assertEqual(self.run_todo("list"), "1. [ ] Call Ada")

    def test_all_numbers_are_those_from_before_the_command_in_any_order(self):
        before = self.file.read_bytes()
        for numbers, left in (
            (["1", "3"], "1. [ ] Call Ada"),
            (["3", "1"], "1. [ ] Call Ada"),
            (["1", "2"], "1. [ ] Water plants"),
        ):
            with self.subTest(numbers=numbers):
                self.file.write_bytes(before)
                self.assertEqual(self.run_todo("remove", *numbers), left)

    def test_the_same_number_twice_counts_once(self):
        self.assertEqual(self.run_todo("remove", "1", "1"), "1. [ ] Call Ada\n2. [ ] Water plants")

    def test_removing_every_task_at_once_leaves_nothing_to_do(self):
        self.assertEqual(self.run_todo("remove", "1", "2", "3"), "Nothing to do")
        self.assertEqual(self.run_todo("list"), "Nothing to do")

    def test_one_missing_number_among_several_removes_nothing(self):
        before = self.files()
        for numbers, named in ((["9", "1"], "9"), (["1", "9", "7"], "9"), (["1", "7", "9"], "7"), (["1", "0"], "0")):
            with self.subTest(numbers=numbers):
                result = self.run_program("remove", *numbers)
                self.assertEqual((result.stdout, result.stderr), ("", f"There is no task {named}\n"))
                self.assertEqual(result.returncode, 1)
                self.assertEqual(self.files(), before)

    def test_one_restore_brings_back_all_removed_tasks(self):
        before = self.run_todo("list")
        self.run_todo("remove", "1", "3")
        self.assertEqual(self.run_todo("restore"), before)

    def test_one_number_saves_the_list_and_the_backup_as_before(self):
        tasks = json.loads(self.file.read_text())
        before = self.file.read_bytes()
        self.run_todo("remove", "2")
        self.assertEqual(self.file.read_text(), json.dumps([tasks[0], tasks[2]], indent=2))
        self.assertEqual(self.files()["todo.json.bak"], before)

    def test_the_task_is_deleted_and_the_later_ones_move_up(self):
        expected = "1. [ ] Call Ada\n2. [ ] Water plants"
        self.assertEqual(self.run_todo("remove", "1"), expected)
        self.assertEqual(self.run_todo("list"), expected)
        self.assertNotIn("Buy milk", self.file.read_text())

    def test_the_list_that_is_left_is_shown_as_list_does(self):
        self.run_todo("done", "1")
        expected = "2. [ ] Water plants\n1. [x] Buy milk"
        self.assertEqual(self.run_todo("remove", "2"), expected)
        self.assertEqual(self.run_todo("list"), expected)

    def test_removing_the_only_task_leaves_nothing_to_do(self):
        self.run_todo("remove", "3")
        self.run_todo("remove", "2")
        self.assertEqual(self.run_todo("remove", "1"), "Nothing to do")
        self.assertEqual(self.run_todo("list"), "Nothing to do")

    def test_a_missing_task_is_explained_and_nothing_changes(self):
        before = self.file.read_bytes()
        for number in ("9", "4", "0"):
            with self.subTest(number=number):
                result = self.run_program("remove", number)
                self.assertEqual((result.stdout, result.stderr), ("", f"There is no task {number}\n"))
                self.assertEqual(result.returncode, 1)
                self.assertEqual(self.file.read_bytes(), before)

    def test_anything_but_whole_numbers_shows_the_help_text(self):
        before = self.files()
        for words in (
            [], ["x"], ["-1"], ["1.5"], ["²"], [""],
            ["1", "x"], ["1", "-1"], ["1", "²"], ["1", ""], ["9", "x"], ["1-3"], ["1,3"],
        ):
            with self.subTest(words=words):
                result = self.run_program("remove", *words)
                self.assertEqual((result.stdout, result.stderr), ("", todo.__doc__.strip() + "\n"))
                self.assertIn("python3 todo.py remove 1", result.stderr)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(self.files(), before)

    def test_the_help_text_and_the_readme_show_an_example(self):
        readme = Path(todo.__file__).resolve().parent / "README.md"
        for text in (todo.__doc__, readme.read_text()):
            self.assertIn("python3 todo.py remove 1\npython3 todo.py remove 1 3\n", text)


if __name__ == "__main__":
    unittest.main()
