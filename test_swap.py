"""Letting two tasks change places with swap. Run these with: python3 -m unittest"""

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
LINE = "python3 todo.py swap 1 3"
TEXTS = ("Buy milk", "Call Ada", "Water plants", "Pay rent")
UNCHANGED = "1. [ ] Buy milk\n2. [ ] Call Ada\n3. [ ] Water plants\n4. [ ] Pay rent\n"


class SwapTest(unittest.TestCase):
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

    def add_tasks(self, *texts):
        for text in texts:
            self.run_todo("add", text)

    def saved(self):
        return json.loads(self.file.read_text())

    def state(self):
        """Every file in the folder of the list, with its content and the time it was written."""
        return {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.file.parent.iterdir()}

    def assert_run(self, words, stdout, stderr, code):
        result = self.run_program(*words)
        self.assertEqual((result.stdout, result.stderr, result.returncode), (stdout, stderr, code))

    def assert_nothing_written(self, words, stdout, stderr, code):
        """Run the program, and check what it prints and that it changes and creates no file."""
        before = self.state()
        self.assert_run(words, stdout, stderr, code)
        self.assertEqual(self.state(), before)

    def write_untouched(self, tasks=None):
        """Save the list and a backup in a way that the program would not, so that writing them can't go unnoticed."""
        tasks = tasks or [{"text": text, "done": False} for text in TEXTS]
        for path, content in ((self.file, json.dumps(tasks)), (self.file.with_name("todo.json.bak"), "[]")):
            path.write_text(content)
            os.utime(path, (0, 0))

    def test_two_tasks_change_places_in_either_order_of_the_numbers(self):
        printed = "1. [ ] Water plants\n2. [ ] Call Ada\n3. [ ] Buy milk\n4. [ ] Pay rent\n"
        for first, second in (("1", "3"), ("3", "1")):
            with self.subTest(first=first, second=second):
                self.file.unlink(missing_ok=True)
                self.add_tasks(*TEXTS)
                self.assert_run(["swap", first, second], printed, "", 0)
                self.assertEqual(
                    [task["text"] for task in self.saved()], ["Water plants", "Call Ada", "Buy milk", "Pay rent"]
                )

    def test_both_tasks_keep_all_that_they_have_and_the_others_keep_their_numbers(self):
        tasks = [
            {"text": "Buy milk", "done": False, "due": "2027-01-31"},
            {"text": "Call Ada", "done": True, "important": True},
            {"text": "Water plants", "done": True, "due": "2026-05-01", "important": True},
            {"text": "x" * 201, "done": False},  # longer than add allows, as an older list may have it
        ]
        self.file.write_text(json.dumps(tasks))
        self.run_todo("swap", "1", "3")
        self.assertEqual(self.saved(), [tasks[2], tasks[1], tasks[0], tasks[3]])

    def test_an_open_and_a_finished_task_change_places_and_open_tasks_come_first(self):
        self.add_tasks("Buy milk", "Call Ada", "Water plants")
        self.run_todo("done", "2")
        printed = "2. [ ] Buy milk\n3. [ ] Water plants\n1. [x] Call Ada"
        self.assert_run(["swap", "1", "2"], printed + "\n", "", 0)
        self.assertEqual(self.run_todo("list"), printed)

    def test_the_same_number_twice_writes_nothing(self):
        self.write_untouched()
        self.assert_nothing_written(["swap", "2", "2"], UNCHANGED, "", 0)

    def test_two_tasks_that_are_alike_write_nothing(self):
        self.write_untouched([{"text": "Buy milk", "done": False}] * 2)
        self.assert_nothing_written(["swap", "1", "2"], "1. [ ] Buy milk\n2. [ ] Buy milk\n", "", 0)

    def test_a_number_that_is_not_on_the_list_is_explained(self):
        self.write_untouched()
        for first, second, missing in (
            ("9", "1", 9), ("1", "9", 9), ("0", "1", 0), ("1", "0", 0), ("5", "5", 5), ("9", "0", 9), ("0", "9", 0),
        ):
            with self.subTest(first=first, second=second):
                self.assert_nothing_written(["swap", first, second], "", f"There is no task {missing}\n", 1)

    def test_a_wrong_number_without_a_list_creates_no_file(self):
        self.assert_nothing_written(["swap", "1", "1"], "", "There is no task 1\n", 1)

    def test_anything_but_two_whole_numbers_prints_the_help_text(self):
        self.assertIn(LINE, HELP.splitlines())
        self.write_untouched()
        for words in (
            [], ["1"], ["1", "x"], ["x", "1"], ["-1", "2"], ["1", "-2"], ["1", "2", "3"], ["9", "x"],
            ["1.5", "1"], ["", "1"], ["1", "²"],
        ):
            with self.subTest(words=words):
                self.assert_nothing_written(["swap", *words], "", HELP, 1)

    def test_one_restore_brings_back_the_order_from_before(self):
        self.add_tasks(*TEXTS)
        before = self.saved()
        self.run_todo("swap", "1", "3")
        self.assert_run(["restore"], UNCHANGED, "", 0)
        self.assertEqual(self.saved(), before)

    def test_the_help_text_has_the_new_line(self):
        self.assertIn(LINE, todo.__doc__.splitlines())

    def test_the_readme_has_the_new_line(self):
        first_block = README.read_text().split("```bash\n")[1].split("```")[0]
        self.assertIn(LINE, first_block.splitlines())

    def test_move_and_other_commands_behave_as_before(self):
        self.add_tasks("Buy milk", "Call Ada", "Water plants")
        for words, printed in (
            (["move", "3", "1"], "1. [ ] Water plants\n2. [ ] Buy milk\n3. [ ] Call Ada"),
            (["done", "1"], "2. [ ] Buy milk\n3. [ ] Call Ada\n1. [x] Water plants"),
            (["remove", "1"], "1. [ ] Buy milk\n2. [ ] Call Ada"),
            (["count"], "2 open, 0 done"),
        ):
            with self.subTest(words=words):
                self.assertEqual(self.run_todo(*words), printed)

    def test_what_is_left_out_is_still_a_mistake(self):
        self.write_untouched()
        for words in (
            ["swap", "1", "2", "3", "4"], ["swap", "Buy milk", "Call Ada"], ["move", "1", "2", "3"], ["sort"],
        ):
            with self.subTest(words=words):
                self.assert_nothing_written(words, "", HELP, 1)


if __name__ == "__main__":
    unittest.main()
