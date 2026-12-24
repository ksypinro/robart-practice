"""A task that is already on the list is refused."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import todo


class DuplicatesTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "todo.json"
        self.run_todo("add", "Buy milk")

    def run_todo(self, *words):
        return todo.main(list(words), self.file)

    def assert_refused(self, text):
        with self.assertRaises(ValueError) as caught:
            self.run_todo("add", text)
        self.assertEqual(str(caught.exception), '"Buy milk" is already on the list')

    def test_an_open_task_with_the_same_text_is_refused(self):
        self.assert_refused("Buy milk")
        self.assert_refused(" Buy milk ")

    def test_nothing_is_added_and_the_program_ends_with_an_error(self):
        before = self.file.read_text()
        result = subprocess.run(
            [sys.executable, str(Path(todo.__file__).resolve()), "add", "Buy milk"],
            cwd=self.file.parent, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, '"Buy milk" is already on the list\n')
        self.assertEqual(result.stdout, "")
        self.assertEqual(self.file.read_text(), before)

    def test_upper_and_lower_case_count_as_the_same(self):
        self.assert_refused("buy MILK")
        self.assertEqual(self.run_todo("list"), "1. [ ] Buy milk")

    def test_a_done_task_can_be_added_again(self):
        self.run_todo("done", "1")
        self.assertEqual(self.run_todo("add", "Buy milk"), "1. [x] Buy milk\n2. [ ] Buy milk")
        self.assert_refused("Buy milk")


if __name__ == "__main__":
    unittest.main()
