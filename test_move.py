"""Moving a task to another place with move. Run these with: python3 -m unittest"""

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
LINE = "python3 todo.py move 3 1"
TEXTS = ("Buy milk", "Call Ada", "Water plants", "Pay rent")


class MoveTest(unittest.TestCase):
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

    def assert_move(self, number, place, printed, order):
        """Run move, and check what it prints and the order that it saves."""
        result = self.run_program("move", number, place)
        self.assertEqual((result.stdout, result.stderr, result.returncode), (printed, "", 0))
        self.assertEqual([task["text"] for task in self.saved()], order)

    def assert_mistake(self, words, message):
        """Run the program, and check that it explains the mistake and leaves the file as it is."""
        before = (self.file.read_bytes(), self.file.stat().st_mtime_ns)
        result = self.run_program(*words)
        self.assertEqual((result.stdout, result.stderr, result.returncode), ("", message, 1))
        self.assertEqual((self.file.read_bytes(), self.file.stat().st_mtime_ns), before)

    def write_untouched(self):
        """Save four tasks in a way that the program would not, so that writing them again can't go unnoticed."""
        self.file.write_text(json.dumps([{"text": text, "done": False} for text in TEXTS]))
        os.utime(self.file, (0, 0))

    def test_a_task_moves_up_and_the_others_make_room(self):
        self.add_tasks(*TEXTS)
        self.assert_move(
            "3", "1",
            "1. [ ] Water plants\n2. [ ] Buy milk\n3. [ ] Call Ada\n4. [ ] Pay rent\n",
            ["Water plants", "Buy milk", "Call Ada", "Pay rent"],
        )

    def test_a_task_moves_down(self):
        self.add_tasks(*TEXTS)
        self.assert_move(
            "1", "3",
            "1. [ ] Call Ada\n2. [ ] Water plants\n3. [ ] Buy milk\n4. [ ] Pay rent\n",
            ["Call Ada", "Water plants", "Buy milk", "Pay rent"],
        )

    def test_the_numbers_are_those_of_list_and_open_tasks_come_first(self):
        self.add_tasks("Buy milk", "Call Ada", "Water plants")
        self.run_todo("done", "2")
        printed = "2. [ ] Buy milk\n3. [ ] Water plants\n1. [x] Call Ada"
        self.assert_move("2", "1", printed + "\n", ["Call Ada", "Buy milk", "Water plants"])
        self.assertEqual(self.run_todo("list"), printed)

    def test_every_task_keeps_all_that_it_has(self):
        tasks = [
            {"text": "Buy milk", "done": False, "due": "2027-01-31"},
            {"text": "Call Ada", "done": True, "important": True},
            {"text": "Water plants", "done": True, "due": "2026-05-01", "important": True},
            {"text": "x" * 201, "done": False},  # longer than add allows, as an older list may have it
        ]
        self.file.write_text(json.dumps(tasks))
        self.run_todo("move", "3", "1")
        self.assertEqual(self.saved(), [tasks[2], tasks[0], tasks[1], tasks[3]])
        self.run_todo("move", "1", "4")
        self.assertEqual(self.saved(), [tasks[0], tasks[1], tasks[3], tasks[2]])

    def test_moving_a_task_to_its_own_place_keeps_the_order(self):
        self.add_tasks(*TEXTS)
        self.assert_move(
            "2", "2",
            "1. [ ] Buy milk\n2. [ ] Call Ada\n3. [ ] Water plants\n4. [ ] Pay rent\n",
            list(TEXTS),
        )

    def test_a_task_or_place_that_does_not_exist_is_explained(self):
        self.write_untouched()
        for number, place, missing in (
            ("9", "1", 9), ("3", "9", 9), ("3", "0", 0), ("0", "1", 0), ("5", "1", 5), ("1", "5", 5),
            ("9", "0", 9), ("0", "9", 0),
        ):
            with self.subTest(number=number, place=place):
                self.assert_mistake(["move", number, place], f"There is no task {missing}\n")

    def test_anything_but_two_whole_numbers_prints_the_help_text(self):
        self.write_untouched()
        for words in (
            [], ["3"], ["3", "x"], ["x", "1"], ["3", "1", "2"], ["-1", "1"], ["1", "-1"],
            ["1.5", "1"], ["", "1"], ["1", "²"],
        ):
            with self.subTest(words=words):
                self.assert_mistake(["move", *words], HELP)

    def test_the_help_text_has_the_new_line(self):
        self.assertIn(LINE, todo.__doc__.splitlines())

    def test_the_readme_has_the_new_line(self):
        first_block = README.read_text().split("```bash\n")[1].split("```")[0]
        self.assertIn(LINE, first_block.splitlines())

    def test_other_commands_print_and_save_as_before(self):
        for words, printed in (
            (["add", "Buy milk"], "1. [ ] Buy milk"),
            (["add", "Call Ada"], "1. [ ] Buy milk\n2. [ ] Call Ada"),
            (["done", "1"], "2. [ ] Call Ada\n1. [x] Buy milk"),
            (["next"], "2. [ ] Call Ada"),
            (["undo", "1"], "1. [ ] Buy milk\n2. [ ] Call Ada"),
            (["star", "2"], "1. [ ] Buy milk\n2. [ ] ! Call Ada"),
            (["remove", "1"], "1. [ ] ! Call Ada"),
            (["count"], "1 open, 0 done"),
        ):
            with self.subTest(words=words):
                self.assertEqual(self.run_todo(*words), printed)
        self.assertEqual(
            self.file.read_text(), json.dumps([{"text": "Call Ada", "done": False, "important": True}], indent=2)
        )

    def test_what_is_left_out_is_still_a_mistake(self):
        self.write_untouched()
        for words in (
            ["move", "1", "2", "3"], ["move", "3", "top"], ["move", "3", "up"], ["move", "3", "last"],
            ["sort"], ["list", "--sort"],
        ):
            with self.subTest(words=words):
                self.assert_mistake(words, HELP)


if __name__ == "__main__":
    unittest.main()
