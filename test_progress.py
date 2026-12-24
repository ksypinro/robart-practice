"""Showing how much of the list is done with progress. Run these with: python3 -m unittest"""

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
LINE = "python3 todo.py progress"
PARAGRAPH = (
    "`progress` shows how much of the list is done, such as `[###-------] 30%`. "
    "The percentage is rounded down, so 100% only appears when every task is done."
)


class ProgressTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "todo.json"

    def fill(self, done, total):
        """Write a list of total tasks, of which done are finished."""
        tasks = [{"text": f"Task {i}", "done": i < done} for i in range(total)]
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

    def assert_prints(self, done, total, line):
        with self.subTest(done=done, total=total):
            self.fill(done, total)
            result = self.run_program("progress")
            self.assertEqual((result.stdout, result.stderr, result.returncode), (line + "\n", "", 0))

    def test_one_line_shows_a_bar_and_the_percentage(self):
        self.assert_prints(3, 10, "[###-------] 30%")

    def test_the_percentage_is_rounded_down(self):
        self.assert_prints(2, 3, "[######----] 66%")
        self.assert_prints(29, 100, "[##--------] 29%")
        self.assert_prints(199, 200, "[#########-] 99%")

    def test_the_bar_is_empty_with_nothing_done_and_full_only_with_all_done(self):
        self.assert_prints(0, 3, "[----------] 0%")
        self.assert_prints(1, 11, "[----------] 9%")
        self.assert_prints(1, 10, "[#---------] 10%")
        self.assert_prints(3, 3, "[##########] 100%")
        self.assert_prints(999, 1000, "[#########-] 99%")

    def test_an_empty_list_or_no_file_has_nothing_to_do(self):
        for content in (None, "[]"):
            with self.subTest(content=content):
                if content is not None:
                    self.file.write_text(content)
                result = self.run_program("progress")
                self.assertEqual((result.stdout, result.stderr, result.returncode), ("Nothing to do\n", "", 0))

    def test_another_word_shows_the_help_text(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about progress
        self.fill(1, 2)
        before = self.state()
        for words in (["x"], ["1"], [""], ["x", "y"]):
            with self.subTest(words=words):
                result = self.run_program("progress", *words)
                self.assertEqual((result.stdout, result.stderr, result.returncode), ("", HELP, 1))
                self.assertEqual(self.state(), before)

    def test_no_file_is_changed_or_created(self):
        backup = self.file.with_name("todo.json.bak")
        self.assertEqual(self.run_program("progress").returncode, 0)
        self.assertEqual(self.state(), {})
        for with_backup in (False, True):
            with self.subTest(with_backup=with_backup):
                self.fill(1, 2)
                if with_backup:
                    backup.write_text("[]")
                for path in self.file.parent.iterdir():
                    os.utime(path, (0, 0))  # long ago, so that writing a file again can't go unnoticed
                before = self.state()
                self.assertEqual(self.run_program("progress").returncode, 0)
                self.assertEqual(self.state(), before)

    def test_the_help_text_has_the_new_line(self):
        self.assertIn(LINE, todo.__doc__.strip().splitlines())

    def test_the_readme_has_the_new_line(self):
        first_block = README.read_text().split("```bash\n")[1].split("```")[0]
        self.assertIn(LINE, first_block.splitlines())

    def test_the_readme_has_the_new_paragraph(self):
        self.assertIn(PARAGRAPH, README.read_text().split("\n\n"))


if __name__ == "__main__":
    unittest.main()
