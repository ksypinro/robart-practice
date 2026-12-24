"""Clearing all finished tasks. Run these with: python3 -m unittest"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import todo


class ClearTest(unittest.TestCase):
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

    def fill(self, *texts):
        for text in texts:
            self.run_todo("add", text)

    def assert_prints(self, words, expected):
        result = self.run_program(*words)
        self.assertEqual((result.stdout, result.stderr, result.returncode), (expected + "\n", "", 0))

    def test_finished_tasks_are_deleted_and_the_open_ones_numbered_from_1(self):
        self.fill("Buy milk", "Call Ada", "Water plants", "Read book")
        self.run_todo("done", "1", "3")
        expected = "1. [ ] Call Ada\n2. [ ] Read book"
        self.assert_prints(["clear"], expected)
        self.assert_prints(["list"], expected)
        content = self.file.read_text()
        self.assertNotIn("Buy milk", content)
        self.assertNotIn("Water plants", content)

    def test_if_no_task_is_left_there_is_nothing_to_do(self):
        self.fill("Buy milk", "Call Ada")
        self.run_todo("done", "1", "2")
        self.assert_prints(["clear"], "Nothing to do")
        self.assert_prints(["list"], "Nothing to do")

    def test_an_empty_list_or_no_file_has_nothing_to_do(self):
        self.assert_prints(["clear"], "Nothing to do")
        self.assertEqual(list(self.file.parent.iterdir()), [])
        self.file.write_text("[]")
        self.assert_prints(["clear"], "Nothing to do")
        self.assertEqual(self.file.read_text(), "[]")

    def test_without_a_finished_task_nothing_changes_and_the_list_is_shown(self):
        # written by hand, so that saving it again would change it
        self.file.write_text('[{"text": "Buy milk", "done": false}, {"text": "Call Ada", "done": false}]')
        before = (self.file.read_bytes(), self.file.stat().st_mtime_ns)
        self.assert_prints(["clear"], "1. [ ] Buy milk\n2. [ ] Call Ada")
        self.assertEqual((self.file.read_bytes(), self.file.stat().st_mtime_ns), before)

    def test_another_word_shows_the_help_text(self):
        self.fill("Buy milk")
        self.run_todo("done", "1")
        before = self.file.read_bytes()
        for words in (["x"], ["1"], [""], ["x", "y"]):
            with self.subTest(words=words):
                result = self.run_program("clear", *words)
                self.assertEqual((result.stdout, result.stderr), ("", todo.__doc__.strip() + "\n"))
                self.assertIn("python3 todo.py clear", result.stderr)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(self.file.read_bytes(), before)

    def test_the_help_text_and_the_readme_show_an_example(self):
        readme = Path(todo.__file__).resolve().parent / "README.md"
        for text in (todo.__doc__, readme.read_text()):
            self.assertIn("python3 todo.py clear\n", text)


if __name__ == "__main__":
    unittest.main()
