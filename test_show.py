"""Showing a single task with show. Run these with: python3 -m unittest"""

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
LINE = "python3 todo.py show 1"
DAMAGED = "todo.json is damaged. Move it away to start a new list\n"


def task(text, done=False, **more):
    return {"text": text, "done": done, **more}


class ShowTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "todo.json"

    def fill(self, *tasks):
        self.file.write_text(json.dumps(tasks))  # not laid out as the program saves it

    def run_program(self, *words):
        """Run the real program in the folder of the list, as a person would."""
        return subprocess.run(
            [sys.executable, str(Path(todo.__file__).resolve()), *words],
            cwd=self.file.parent, capture_output=True, text=True,
            env={**os.environ, "TODO_FILE": ""},  # never the list that the person running the tests has chosen
        )

    def state(self):
        """Every file in the folder of the list, with its content and the time it was written."""
        return {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.file.parent.iterdir()}

    def assert_run(self, words, stdout, stderr="", code=0):
        """Run the program, and check what it prints and that it changes and creates no file."""
        for path in self.file.parent.iterdir():
            os.utime(path, (0, 0))  # long ago, so that writing a file again can't go unnoticed
        before = self.state()
        result = self.run_program(*words)
        self.assertEqual((result.stdout, result.stderr, result.returncode), (stdout, stderr, code))
        self.assertEqual(self.state(), before)

    def test_only_the_task_is_printed_with_its_number_star_and_due_date(self):
        self.fill(task("Buy milk", important=True, due="2027-01-31"), task("Call Ada"))
        self.assert_run(["show", "1"], "1. [ ] ! Buy milk (due 2027-01-31)\n")

    def test_the_number_is_the_one_that_list_shows(self):
        self.fill(task("Buy milk", done=True), task("Call Ada"))
        self.assert_run(["list"], "2. [ ] Call Ada\n1. [x] Buy milk\n")
        self.assert_run(["show", "1"], "1. [x] Buy milk\n")
        self.assert_run(["show", "2"], "2. [ ] Call Ada\n")

    def test_open_and_finished_tasks_with_a_line_break_are_printed_whole(self):
        self.fill(task("Water\nplants"), task("Mop\nthe floor", done=True, important=True, due="2026-01-01"))
        self.assert_run(["show", "1"], "1. [ ] Water\nplants\n")
        self.assert_run(["show", "2"], "2. [x] ! Mop\nthe floor (due 2026-01-01)\n")

    def test_a_number_that_is_not_on_the_list_is_explained(self):
        for content in (None, "[]", json.dumps([task("Buy milk"), task("Call Ada", done=True)])):
            if content is not None:
                self.file.write_text(content)
            for number in ("9", "0", "3"):
                with self.subTest(content=content, number=number):
                    self.assert_run(["show", number], "", f"There is no task {number}\n", 1)

    def test_anything_but_one_whole_number_is_a_mistake(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about show
        wrong = (
            [], ["x"], ["-1"], [""], ["1.5"], ["+1"], [" 1"], ["1 2"], ["1", "2"], ["1", "3"], ["all"],
            ["milk"], ["1", ""],
        )
        for content in (None, json.dumps([task("Buy milk"), task("Call Ada")])):
            if content is not None:
                self.file.write_text(content)
            for words in wrong:
                with self.subTest(content=content, words=words):
                    self.assert_run(["show", *words], "", HELP, 1)

    def test_a_damaged_file_is_explained_and_kept(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about show
        for content in (b"not json", b"", b"\xff\xfe\x00"):
            with self.subTest(content=content):
                self.file.write_bytes(content)
                self.assert_run(["show", "1"], "", DAMAGED, 1)

    def test_no_file_is_changed_or_created(self):
        self.assert_run(["show", "1"], "", "There is no task 1\n", 1)
        self.assertEqual(self.state(), {})
        self.fill(task("Buy milk"))
        self.assert_run(["show", "1"], "1. [ ] Buy milk\n")
        self.assertEqual(list(self.state()), ["todo.json"])  # no backup
        self.file.with_name("todo.json.bak").write_text("[]")
        self.assert_run(["show", "1"], "1. [ ] Buy milk\n")
        self.assert_run(["show", "9"], "", "There is no task 9\n", 1)

    def test_the_help_text_has_the_new_line(self):
        self.assertIn(LINE, todo.__doc__.strip().splitlines())
        self.assert_run(["help"], HELP)
        self.assertEqual(HELP.splitlines()[-1], "python3 todo.py help")

    def test_the_readme_has_the_new_line(self):
        first_block = README.read_text().split("```bash\n")[1].split("```")[0]
        self.assertIn(LINE, first_block.splitlines())


if __name__ == "__main__":
    unittest.main()
