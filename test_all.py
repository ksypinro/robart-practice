"""Finishing every open task at once with done all. Run these with: python3 -m unittest"""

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
LINE = "python3 todo.py done all"


class AllTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "todo.json"

    def run_program(self, *words):
        """Run the real program in the folder of the list, as a person would."""
        return subprocess.run(
            [sys.executable, str(Path(todo.__file__).resolve()), *words],
            cwd=self.file.parent, capture_output=True, text=True,
            env={**os.environ, "TODO_FILE": ""},  # never the list that the person running the tests has chosen
        )

    def assert_run(self, words, stdout, stderr="", code=0):
        result = self.run_program(*words)
        self.assertEqual((result.stdout, result.stderr, result.returncode), (stdout, stderr, code))

    def write(self, *tasks):
        self.file.write_text(json.dumps(tasks))

    def saved(self):
        return json.loads(self.file.read_text())

    def write_untouched(self):
        """Save tasks in a way that the program would not, so that writing them again can't go unnoticed."""
        self.write({"text": "Buy milk", "done": False}, {"text": "Call Ada", "done": True})
        os.utime(self.file, (0, 0))

    def assert_mistake(self, words, message):
        """Run the program, and check that it explains the mistake and leaves the file as it is."""
        before = (self.file.read_bytes(), self.file.stat().st_mtime_ns)
        self.assert_run(words, "", message, 1)
        self.assertEqual((self.file.read_bytes(), self.file.stat().st_mtime_ns), before)

    def test_every_open_task_is_finished_and_the_list_is_printed_once(self):
        self.write(
            {"text": "Buy milk", "done": False},
            {"text": "Call Ada", "done": True},
            {"text": "Water plants", "done": False, "due": "2027-01-31"},
        )
        printed = "1. [x] Buy milk\n2. [x] Call Ada\n3. [x] Water plants (due 2027-01-31)\n"
        self.assert_run(["done", "all"], printed)
        self.assertEqual([task["done"] for task in self.saved()], [True, True, True])
        self.assert_run(["list"], printed)

    def test_every_task_keeps_all_that_it_has(self):
        tasks = [
            {"text": "Buy milk", "done": False, "due": "2027-01-31", "important": True},
            {"text": "Call Ada", "done": True, "important": True},
            {"text": "x" * 201, "done": False},  # longer than add allows, as an older list may have it
            {"text": "Buy milk", "done": True, "due": "2026-05-01"},
        ]
        self.write(*tasks)
        self.assert_run(
            ["done", "all"],
            "1. [x] ! Buy milk (due 2027-01-31)\n2. [x] ! Call Ada\n"
            f"3. [x] {'x' * 201}\n4. [x] Buy milk (due 2026-05-01)\n",
        )
        self.assertEqual(self.saved(), [{**task, "done": True} for task in tasks])

    def test_with_only_finished_tasks_the_list_is_printed(self):
        tasks = [{"text": "Buy milk", "done": True}, {"text": "Call Ada", "done": True}]
        self.write(*tasks)
        self.assert_run(["done", "all"], "1. [x] Buy milk\n2. [x] Call Ada\n")
        self.assertEqual(self.saved(), tasks)

    def test_with_an_empty_list_there_is_nothing_to_do(self):
        self.write()
        self.assert_run(["done", "all"], "Nothing to do\n")
        self.assertEqual(self.saved(), [])

    def test_without_a_list_file_there_is_nothing_to_do(self):
        self.assert_run(["done", "all"], "Nothing to do\n")
        missing = self.file.parent / "missing" / "todo.json"  # list works here too
        self.assertEqual(todo.main(["done", "all"], missing), "Nothing to do")

    def test_all_in_another_place_or_spelling_is_a_mistake(self):
        self.write_untouched()
        for words in (["done", "ALL"], ["done", "All"], ["done", "all", "1"], ["done", "1", "all"],
                      ["done", "all", "all"]):
            with self.subTest(words=words):
                self.assert_mistake(words, HELP)

    def test_done_with_numbers_works_as_before(self):
        self.write(*({"text": text, "done": False} for text in ("Buy milk", "Call Ada", "Water plants")))
        self.assert_run(["done", "1", "3"], "2. [ ] Call Ada\n1. [x] Buy milk\n3. [x] Water plants\n")
        self.assert_mistake(["done", "9"], "There is no task 9\n")

    def test_what_is_left_out_is_still_a_mistake(self):
        self.write_untouched()
        for words in (["undo", "all"], ["remove", "all"], ["star", "all"], ["done", "--all"], ["done", "*"]):
            with self.subTest(words=words):
                self.assert_mistake(words, HELP)

    def test_the_help_text_has_the_new_line(self):
        self.assertIn(LINE, todo.__doc__.splitlines())

    def test_the_readme_has_the_new_line(self):
        first_block = README.read_text().split("```bash\n")[1].split("```")[0]
        self.assertIn(LINE, first_block.splitlines())


if __name__ == "__main__":
    unittest.main()
