"""Marking a task as important with star. Run these with: python3 -m unittest"""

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
LINE = "python3 todo.py star 1"


class StarTest(unittest.TestCase):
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

    def saved(self):
        return json.loads(self.file.read_text())

    def test_star_marks_a_task_and_prints_the_whole_list(self):
        self.run_todo("add", "Buy milk", "--due", "2027-01-31")
        self.run_todo("add", "Call Ada")
        result = self.run_program("star", "1")
        self.assertEqual(
            (result.stdout, result.stderr, result.returncode),
            ("1. [ ] ! Buy milk (due 2027-01-31)\n2. [ ] Call Ada\n", "", 0),
        )

    def test_star_again_takes_the_mark_away(self):
        self.run_todo("add", "Buy milk", "--due", "2027-01-31")
        self.run_todo("add", "Call Ada")
        self.run_todo("star", "1")
        result = self.run_program("star", "1")
        self.assertEqual(
            (result.stdout, result.stderr, result.returncode),
            ("1. [ ] Buy milk (due 2027-01-31)\n2. [ ] Call Ada\n", "", 0),
        )

    def test_every_command_that_prints_tasks_shows_the_mark(self):
        self.run_todo("add", "Buy milk")
        self.run_todo("add", "Call Ada")
        self.run_todo("add", "Water plants")
        self.run_todo("star", "2")
        whole = "1. [ ] Buy milk\n2. [ ] ! Call Ada\n3. [ ] Water plants"
        self.assertEqual(self.run_todo("list"), whole)
        self.assertEqual(self.run_todo("list", "--open"), whole)
        self.assertEqual(self.run_todo("find", "ada"), "2. [ ] ! Call Ada")
        self.assertEqual(self.run_todo("next"), "1. [ ] Buy milk")  # the important task is not preferred
        self.assertEqual(self.run_todo("add", "Pay rent"), whole + "\n4. [ ] Pay rent")
        self.assertEqual(
            self.run_todo("edit", "4", "Pay the rent"), whole + "\n4. [ ] Pay the rent"
        )
        self.assertEqual(self.run_todo("remove", "4"), whole)
        finished = "1. [ ] Buy milk\n3. [ ] Water plants\n2. [x] ! Call Ada"
        self.assertEqual(self.run_todo("done", "2"), finished)
        self.assertEqual(self.run_todo("list"), finished)
        self.assertEqual(self.run_todo("find", "ada"), "2. [x] ! Call Ada")
        self.assertEqual(self.run_todo("undo", "2"), whole)
        self.run_todo("done", "1")
        self.assertEqual(self.run_todo("next"), "2. [ ] ! Call Ada")

    def test_a_finished_task_can_be_marked_and_stays_in_its_place(self):
        self.run_todo("add", "Buy milk")
        self.run_todo("add", "Call Ada")
        self.run_todo("done", "1")
        self.assertEqual(self.run_todo("star", "1"), "2. [ ] Call Ada\n1. [x] ! Buy milk")

    def test_the_mark_is_saved_as_a_key_and_not_in_the_text(self):
        self.run_todo("add", "Buy milk")
        self.run_todo("star", "1")
        self.assertEqual(self.saved(), [{"text": "Buy milk", "done": False, "important": True}])
        self.assertIn('"important": true', self.file.read_text())
        self.assertEqual(self.run_todo("find", "!"), "Nothing found")
        self.assertEqual(self.run_todo("find", "! Buy"), "Nothing found")
        with self.assertRaisesRegex(ValueError, '^"Buy milk" is already on the list$'):
            self.run_todo("add", "buy milk")
        self.run_todo("star", "1")
        self.assertEqual(self.saved(), [{"text": "Buy milk", "done": False}])

    def test_done_undo_and_edit_keep_the_mark(self):
        self.run_todo("add", "Buy milk")
        self.run_todo("star", "1")
        for words, text, done in (
            (["done", "1"], "Buy milk", True),
            (["undo", "1"], "Buy milk", False),
            (["edit", "1", "Buy bread"], "Buy bread", False),
        ):
            with self.subTest(words=words):
                self.run_todo(*words)
                self.assertEqual(self.saved(), [{"text": text, "done": done, "important": True}])

    def test_an_older_list_file_is_read_and_shows_no_marks(self):
        self.file.write_text('[{"text": "Buy milk", "done": false}, {"text": "Call Ada", "done": true}]')
        self.assertEqual(self.run_todo("list"), "1. [ ] Buy milk\n2. [x] Call Ada")

    def test_mistakes_are_explained_and_change_nothing(self):
        self.file.write_text('[{"text": "Buy milk", "done": false}]')  # not laid out as the program saves it
        os.utime(self.file, (0, 0))  # long ago, so that writing the file again can't go unnoticed
        before = (self.file.read_bytes(), self.file.stat().st_mtime_ns)
        cases = [(["star", "9"], "There is no task 9\n"), (["star", "0"], "There is no task 0\n")]
        cases += [
            (words, HELP)
            for words in (["star"], ["star", "x"], ["star", "1", "2"], ["star", "-1"], ["star", ""], ["star", "²"])
        ]
        for words, message in cases:
            with self.subTest(words=words):
                result = self.run_program(*words)
                self.assertEqual((result.stdout, result.stderr, result.returncode), ("", message, 1))
                self.assertEqual((self.file.read_bytes(), self.file.stat().st_mtime_ns), before)

    def test_the_help_text_has_the_new_line(self):
        self.assertIn(LINE, todo.__doc__.splitlines())

    def test_the_readme_has_the_new_line(self):
        first_block = README.read_text().split("```bash\n")[1].split("```")[0]
        self.assertIn(LINE, first_block.splitlines())

    def test_without_an_important_task_commands_print_and_save_as_before(self):
        for words, printed in (
            (["add", "Buy milk"], "1. [ ] Buy milk"),
            (["add", "Call Ada", "--due", "2026-05-01"], "1. [ ] Buy milk\n2. [ ] Call Ada (due 2026-05-01)"),
            (["done", "1"], "2. [ ] Call Ada (due 2026-05-01)\n1. [x] Buy milk"),
            (["next"], "2. [ ] Call Ada (due 2026-05-01)"),
            (["undo", "1"], "1. [ ] Buy milk\n2. [ ] Call Ada (due 2026-05-01)"),
            (["edit", "1", "Buy bread"], "1. [ ] Buy bread\n2. [ ] Call Ada (due 2026-05-01)"),
            (["find", "ada"], "2. [ ] Call Ada (due 2026-05-01)"),
            (["count"], "2 open, 0 done"),
            (["remove", "2"], "1. [ ] Buy bread"),
            (["list", "--open"], "1. [ ] Buy bread"),
        ):
            with self.subTest(words=words):
                self.assertEqual(self.run_todo(*words), printed)
        self.assertEqual(self.file.read_text(), json.dumps([{"text": "Buy bread", "done": False}], indent=2))

    def test_what_is_left_out_is_still_a_mistake(self):
        self.run_todo("add", "Buy milk")
        before = self.file.read_bytes()
        for words in (["unstar", "1"], ["add", "Call Ada", "--star"], ["list", "--important"], ["count", "--important"]):
            with self.subTest(words=words):
                with self.assertRaises(ValueError) as caught:
                    self.run_todo(*words)
                self.assertEqual(str(caught.exception) + "\n", HELP)
                self.assertEqual(self.file.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
