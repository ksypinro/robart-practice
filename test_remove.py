"""Removing a task from the list. Run these with: python3 -m unittest"""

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

    def test_anything_but_one_number_shows_the_help_text(self):
        before = self.file.read_bytes()
        for words in ([], ["1", "2"], ["x"], ["-1"], ["1.5"], ["²"], [""]):
            with self.subTest(words=words):
                result = self.run_program("remove", *words)
                self.assertEqual((result.stdout, result.stderr), ("", todo.__doc__.strip() + "\n"))
                self.assertIn("python3 todo.py remove 1", result.stderr)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(self.file.read_bytes(), before)

    def test_the_help_text_and_the_readme_show_an_example(self):
        readme = Path(todo.__file__).resolve().parent / "README.md"
        for text in (todo.__doc__, readme.read_text()):
            self.assertIn("python3 todo.py remove 1\n", text)


if __name__ == "__main__":
    unittest.main()
