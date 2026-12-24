"""Finishing several tasks at once."""

import tempfile
import unittest
from pathlib import Path

import todo


class SeveralTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "todo.json"
        for text in ("Buy milk", "Call Ada", "Water plants"):
            self.run_todo("add", text)

    def run_todo(self, *words):
        return todo.main(list(words), self.file)

    def assert_refused(self, message, *words):
        """The command fails with this message, and changes nothing."""
        before = self.file.read_text()
        with self.assertRaises(ValueError) as caught:
            self.run_todo(*words)
        self.assertEqual(str(caught.exception), message)
        self.assertEqual(self.file.read_text(), before)

    def test_several_tasks_are_finished_and_the_list_is_shown_once(self):
        expected = "2. [ ] Call Ada\n1. [x] Buy milk\n3. [x] Water plants"
        self.assertEqual(self.run_todo("done", "1", "3"), expected)
        self.assertEqual(self.run_todo("list"), expected)

    def test_a_wrong_number_finishes_nothing(self):
        self.assert_refused("There is no task 7", "done", "1", "7")
        self.assert_refused("There is no task 9", "done", "1", "9", "7", "3")
        self.assert_refused("There is no task 0", "done", "3", "0")

    def test_the_same_number_twice_counts_once(self):
        self.assertEqual(self.run_todo("done", "1", "1"), "2. [ ] Call Ada\n3. [ ] Water plants\n1. [x] Buy milk")

    def test_a_finished_task_stays_finished(self):
        self.run_todo("done", "1")
        self.assertEqual(self.run_todo("done", "1", "2"), "3. [ ] Water plants\n1. [x] Buy milk\n2. [x] Call Ada")

    def test_a_word_that_is_not_a_number_shows_the_usage_text(self):
        usage = todo.__doc__.strip()
        self.assert_refused(usage, "done", "x")
        self.assert_refused(usage, "done", "1", "x")
        self.assert_refused(usage, "done", "7", "x")


if __name__ == "__main__":
    unittest.main()
