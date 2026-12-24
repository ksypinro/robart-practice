"""Run these with: python3 -m unittest"""

import tempfile
import unittest
from pathlib import Path

import todo


class TodoTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "todo.json"

    def run_todo(self, *words):
        return todo.main(list(words), self.file)

    def test_an_empty_list(self):
        self.assertEqual(self.run_todo("list"), "Nothing to do")

    def test_a_task_is_added_and_finished(self):
        self.run_todo("add", "Buy milk")
        self.run_todo("add", "Call Ada")
        self.assertEqual(self.run_todo("done", "2"), "1. [ ] Buy milk\n2. [x] Call Ada")
        self.assertEqual(self.run_todo("list"), "1. [ ] Buy milk\n2. [x] Call Ada")

    def test_mistakes_are_explained(self):
        for words in (["done", "1"], ["add", " "], ["dance"], []):
            with self.subTest(words=words), self.assertRaises(ValueError):
                self.run_todo(*words)


if __name__ == "__main__":
    unittest.main()
