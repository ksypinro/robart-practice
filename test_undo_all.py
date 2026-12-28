"""Opening every finished task again at once with undo all. Run these with: python3 -m unittest"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import todo

README = Path(todo.__file__).resolve().parent / "README.md"
HELP = todo.__doc__.strip() + "\n"
LINE = "python3 todo.py undo all"


class UndoAllTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.file = self.folder / "todo.json"
        self.backup = self.folder / "todo.json.bak"

    def run_program(self, *words):
        """Run the real program in the folder of the list, as a person would."""
        return subprocess.run(
            [sys.executable, str(Path(todo.__file__).resolve()), *words],
            cwd=self.folder, capture_output=True, text=True,
            env={**os.environ, "TODO_FILE": ""},  # never the list that the person running the tests has chosen
        )

    def assert_run(self, words, stdout, stderr="", code=0):
        result = self.run_program(*words)
        self.assertEqual((result.stdout, result.stderr, result.returncode), (stdout, stderr, code))

    def write(self, *tasks):
        self.file.write_text(json.dumps(tasks))

    def saved(self):
        return json.loads(self.file.read_text())

    def state(self):
        return {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.folder.iterdir()}

    def write_untouched(self):
        """Save a list and a backup in a way that the program would not, so that writing can't go unnoticed."""
        self.write({"text": "Buy milk", "done": False}, {"text": "Call Ada", "done": True})
        self.backup.write_bytes(b"an older backup")
        for path in (self.file, self.backup):
            os.utime(path, (0, 0))

    def assert_mistake(self, words, message):
        """Run the program, and check that it explains the mistake and changes no file."""
        before = self.state()
        self.assert_run(words, "", message, 1)
        self.assertEqual(self.state(), before)

    def test_every_finished_task_is_opened_and_the_list_is_printed_once(self):
        self.write(
            {"text": "Buy milk", "done": True},
            {"text": "Call Ada", "done": False},
            {"text": "Water plants", "done": True, "due": "2027-01-31"},
        )
        printed = "1. [ ] Buy milk\n2. [ ] Call Ada\n3. [ ] Water plants (due 2027-01-31)\n"
        self.assert_run(["undo", "all"], printed)
        self.assertEqual([task["done"] for task in self.saved()], [False, False, False])
        self.assert_run(["list"], printed)

    def test_the_list_is_saved_once(self):
        self.write({"text": "Buy milk", "done": True}, {"text": "Call Ada", "done": True})
        with mock.patch("todo.save", wraps=todo.save) as save:
            todo.main(["undo", "all"], self.file)
        save.assert_called_once()

    def test_every_task_keeps_all_that_it_has(self):
        tasks = [
            {"text": "Buy milk", "done": True, "due": "2027-01-31", "important": True},
            {"text": "Call Ada", "done": False, "important": True},
            {"text": "Water plants", "done": False, "due": "2026-05-01"},
        ]
        self.write(*tasks)
        self.assert_run(
            ["undo", "all"],
            "1. [ ] ! Buy milk (due 2027-01-31)\n2. [ ] ! Call Ada\n3. [ ] Water plants (due 2026-05-01)\n",
        )
        self.assertEqual(self.saved(), [{**task, "done": False} for task in tasks])

    def test_the_same_text_and_a_long_text_are_opened_too(self):
        tasks = [
            {"text": "Buy milk", "done": True},
            {"text": "Buy milk", "done": False},
            {"text": "buy MILK", "done": True},
            {"text": "x" * 201, "done": True},  # longer than add allows, as an older list may have it
        ]
        self.write(*tasks)
        self.assert_run(
            ["undo", "all"],
            f"1. [ ] Buy milk\n2. [ ] Buy milk\n3. [ ] buy MILK\n4. [ ] {'x' * 201}\n",
        )
        self.assertEqual(self.saved(), [{**task, "done": False} for task in tasks])

    def test_with_no_finished_task_the_list_is_printed_and_nothing_is_written(self):
        self.write({"text": "Buy milk", "done": False}, {"text": "Call Ada", "done": False})
        os.utime(self.file, (0, 0))
        for old_backup in (None, b"an older backup"):
            if old_backup:
                self.backup.write_bytes(old_backup)
            with self.subTest(old_backup=old_backup):
                before = self.state()
                self.assert_run(["undo", "all"], "1. [ ] Buy milk\n2. [ ] Call Ada\n")
                self.assertEqual(self.state(), before)

    def test_with_an_empty_list_there_is_nothing_to_do(self):
        self.write()
        os.utime(self.file, (0, 0))
        before = self.state()
        self.assert_run(["undo", "all"], "Nothing to do\n")
        self.assertEqual(self.state(), before)

    def test_without_a_list_file_there_is_nothing_to_do(self):
        self.assert_run(["undo", "all"], "Nothing to do\n")
        self.assertEqual(self.state(), {})

    def test_one_restore_finishes_the_same_tasks_again(self):
        self.write({"text": "Buy milk", "done": True}, {"text": "Call Ada", "done": False},
                   {"text": "Water plants", "done": True})
        before = self.file.read_bytes()
        self.assertEqual(self.run_program("undo", "all").returncode, 0)
        self.assertEqual(self.backup.read_bytes(), before)
        self.assert_run(["restore"], "2. [ ] Call Ada\n1. [x] Buy milk\n3. [x] Water plants\n")
        self.assertEqual([task["done"] for task in self.saved()], [True, False, True])

    def test_all_in_another_place_or_spelling_is_a_mistake(self):
        self.write_untouched()
        for words in (["undo", "ALL"], ["undo", "All"], ["undo", "all", "1"], ["undo", "1", "all"],
                      ["undo", "all", "all"]):
            with self.subTest(words=words):
                self.assert_mistake(words, HELP)

    def test_undo_with_numbers_works_as_before(self):
        self.write({"text": "Buy milk", "done": True}, {"text": "Call Ada", "done": True})
        self.assert_run(["undo", "1"], "1. [ ] Buy milk\n2. [x] Call Ada\n")
        self.write_untouched()
        self.assert_mistake(["undo", "1", "3"], HELP)

    def test_the_help_text_has_the_new_line(self):
        self.assertIn(LINE, todo.__doc__.splitlines())

    def test_the_readme_has_the_new_line(self):
        first_block = README.read_text().split("```bash\n")[1].split("```")[0]
        self.assertIn(LINE, first_block.splitlines())


if __name__ == "__main__":
    unittest.main()
