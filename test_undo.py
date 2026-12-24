"""Opening a finished task again. Run these with: python3 -m unittest"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import todo


class UndoTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "todo.json"
        for text in ("Buy milk", "Call Ada", "Water plants"):
            self.run_todo("add", text)
        self.run_todo("done", "1", "3")

    def run_todo(self, *words):
        return todo.main(list(words), self.file)

    def run_program(self, *words):
        """Run the real program in the folder of the list, as a person would."""
        return subprocess.run(
            [sys.executable, str(Path(todo.__file__).resolve()), *words],
            cwd=self.file.parent, capture_output=True, text=True,
            env={**os.environ, "TODO_FILE": ""},  # never the list that the person running the tests has chosen
        )

    def test_a_finished_task_is_open_again_and_the_list_is_shown(self):
        expected = "1. [ ] Buy milk\n2. [ ] Call Ada\n3. [x] Water plants"
        result = self.run_program("undo", "1")
        self.assertEqual((result.stdout, result.stderr, result.returncode), (expected + "\n", "", 0))
        self.assertEqual(self.run_todo("list"), expected)

    def test_an_open_task_stays_as_it_is_and_the_list_is_shown(self):
        before = self.file.read_bytes()
        result = self.run_program("undo", "2")
        expected = "2. [ ] Call Ada\n1. [x] Buy milk\n3. [x] Water plants\n"
        self.assertEqual((result.stdout, result.stderr, result.returncode), (expected, "", 0))
        self.assertEqual(self.file.read_bytes(), before)

    def test_a_missing_task_is_explained_and_nothing_changes(self):
        before = self.file.read_bytes()
        for number in ("9", "4", "0"):
            with self.subTest(number=number):
                result = self.run_program("undo", number)
                self.assertEqual((result.stdout, result.stderr), ("", f"There is no task {number}\n"))
                self.assertEqual(result.returncode, 1)
                self.assertEqual(self.file.read_bytes(), before)

    def test_anything_but_one_number_shows_the_help_text(self):
        before = self.file.read_bytes()
        for words in ([], ["1", "3"], ["x"], ["1", "x"], ["-1"], ["1.5"], ["²"], [""]):
            with self.subTest(words=words):
                result = self.run_program("undo", *words)
                self.assertEqual((result.stdout, result.stderr), ("", todo.__doc__.strip() + "\n"))
                self.assertIn("python3 todo.py undo 1", result.stderr)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(self.file.read_bytes(), before)

    def test_the_help_text_and_the_readme_show_an_example(self):
        readme = Path(todo.__file__).resolve().parent / "README.md"
        for text in (todo.__doc__, readme.read_text()):
            self.assertIn("python3 todo.py undo 1\n", text)


if __name__ == "__main__":
    unittest.main()
