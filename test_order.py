"""Open tasks are shown before finished ones. Run these with: python3 -m unittest"""

import tempfile
import unittest
from pathlib import Path

import todo


class OrderTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "todo.json"
        for text in ("Buy milk", "Water plants", "Read book", "Wash car"):
            self.run_todo("add", text)

    def run_todo(self, *words):
        return todo.main(list(words), self.file)

    def test_open_tasks_come_first(self):
        self.run_todo("done", "1")
        self.assertEqual(
            self.run_todo("list"), "2. [ ] Water plants\n3. [ ] Read book\n4. [ ] Wash car\n1. [x] Buy milk"
        )

    def test_each_group_stays_in_the_order_of_adding(self):
        self.run_todo("done", "3")
        self.run_todo("done", "1")
        self.assertEqual(
            self.run_todo("list"), "2. [ ] Water plants\n4. [ ] Wash car\n1. [x] Buy milk\n3. [x] Read book"
        )

    def test_done_finishes_the_task_shown_with_that_number(self):
        self.run_todo("done", "1")
        self.assertIn("2. [ ] Water plants", self.run_todo("list"))
        self.run_todo("done", "2")
        self.assertEqual(
            self.run_todo("list"), "3. [ ] Read book\n4. [ ] Wash car\n1. [x] Buy milk\n2. [x] Water plants"
        )

    def test_add_and_done_print_this_order_too(self):
        self.assertEqual(
            self.run_todo("done", "2"), "1. [ ] Buy milk\n3. [ ] Read book\n4. [ ] Wash car\n2. [x] Water plants"
        )
        self.assertEqual(
            self.run_todo("add", "Bake bread"),
            "1. [ ] Buy milk\n3. [ ] Read book\n4. [ ] Wash car\n5. [ ] Bake bread\n2. [x] Water plants",
        )


if __name__ == "__main__":
    unittest.main()
