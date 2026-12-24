"""Counting the open and the finished tasks. Run these with: python3 -m unittest"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import todo


class CountTest(unittest.TestCase):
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

    def fill(self):
        for text in ("Buy milk", "Call Ada", "Water plants"):
            self.run_todo("add", text)
        self.run_todo("done", "2")

    def files(self):
        return sorted(path.name for path in self.file.parent.iterdir())

    def test_one_line_shows_both_numbers(self):
        self.fill()
        result = self.run_program("count")
        self.assertEqual((result.stdout, result.stderr, result.returncode), ("2 open, 1 done\n", "", 0))

    def test_an_empty_list_or_no_file_counts_nothing(self):
        for content in (None, "[]"):
            with self.subTest(content=content):
                if content is not None:
                    self.file.write_text(content)
                result = self.run_program("count")
                self.assertEqual((result.stdout, result.stderr, result.returncode), ("0 open, 0 done\n", "", 0))

    def test_no_file_is_changed_or_created(self):
        self.run_program("count")
        self.assertEqual(self.files(), [])
        self.fill()
        before = (self.file.read_bytes(), self.file.stat().st_mtime_ns)
        self.assertEqual(self.run_program("count").returncode, 0)
        self.assertEqual((self.file.read_bytes(), self.file.stat().st_mtime_ns), before)
        self.assertEqual(self.files(), ["todo.json", "todo.json.bak"])

    def test_another_word_shows_the_help_text(self):
        self.fill()
        before = self.file.read_bytes()
        for words in (["x"], ["1"], [""], ["x", "y"]):
            with self.subTest(words=words):
                result = self.run_program("count", *words)
                self.assertEqual((result.stdout, result.stderr), ("", todo.__doc__.strip() + "\n"))
                self.assertEqual(result.returncode, 1)
                self.assertEqual(self.file.read_bytes(), before)

    def test_the_help_text_and_the_readme_show_an_example(self):
        readme = Path(todo.__file__).resolve().parent / "README.md"
        for text in (todo.__doc__, readme.read_text()):
            self.assertIn("python3 todo.py count\n", text)


if __name__ == "__main__":
    unittest.main()
