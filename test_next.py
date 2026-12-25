"""Printing the first open task with next. Run these with: python3 -m unittest"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import todo

README = Path(todo.__file__).resolve().parent / "README.md"
HELP = todo.__doc__.strip() + "\n"
LINE = "python3 todo.py next"
DAMAGED = "todo.json is damaged. Move it away to start a new list\n"
FILLED = '[{"text": "Buy milk", "done": true}, {"text": "Call Ada", "done": false}]'


class NextTest(unittest.TestCase):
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

    def state(self):
        """Every file in the folder of the list, with its content and the time it was written."""
        return {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.file.parent.iterdir()}

    def assert_run(self, words, stdout, stderr, code):
        """Run the program, and check what it prints and that it changes and creates no file."""
        if self.file.exists():
            os.utime(self.file, (0, 0))  # long ago, so that writing the file again can't go unnoticed
        before = self.state()
        result = self.run_program(*words)
        self.assertEqual((result.stdout, result.stderr, result.returncode), (stdout, stderr, code))
        self.assertEqual(self.state(), before)

    def test_only_the_first_open_task_is_printed(self):
        self.run_todo("add", "Buy milk")
        self.run_todo("add", "Call Ada", "--due", "2026-05-01")
        self.run_todo("add", "Water plants")
        self.run_todo("done", "1")
        self.assert_run(["next"], "2. [ ] Call Ada (due 2026-05-01)\n", "", 0)

    def test_a_task_without_a_due_date_is_printed_without_one(self):
        self.run_todo("add", "Buy milk")
        self.run_todo("add", "Call Ada", "--due", "2026-05-01")
        self.assert_run(["next"], "1. [ ] Buy milk\n", "", 0)

    def test_due_dates_do_not_change_which_task_is_first(self):
        self.run_todo("add", "Pay rent", "--due", "2027-01-31")
        self.run_todo("add", "Call Ada", "--due", "2026-05-01")
        self.assert_run(["next"], "1. [ ] Pay rent (due 2027-01-31)\n", "", 0)

    def test_a_text_with_a_line_break_is_printed_whole(self):
        self.run_todo("add", "Water\nplants", "--due", "2026-05-01")
        self.run_todo("add", "Buy milk")
        self.assert_run(["next"], "1. [ ] Water\nplants (due 2026-05-01)\n", "", 0)

    def test_without_an_open_task_there_is_nothing_to_do(self):
        finished = '[{"text": "Buy milk", "done": true}, {"text": "Call Ada", "done": true}]'
        for content in (None, "[]", finished):
            with self.subTest(content=content):
                if content is not None:
                    self.file.write_text(content)
                self.assert_run(["next"], "Nothing to do\n", "", 0)

    def test_an_existing_list_file_is_not_written_again(self):
        self.file.write_text(FILLED)  # not laid out as the program saves it
        self.assert_run(["next"], "2. [ ] Call Ada\n", "", 0)

    def test_a_word_after_next_is_a_mistake(self):
        for content in (None, FILLED):
            if content is not None:
                self.file.write_text(content)
            for word in ("x", "1", "--open", "next", ""):
                with self.subTest(content=content, word=word):
                    self.assert_run(["next", word], "", HELP, 1)

    def test_next_in_capitals_is_an_unknown_command(self):
        self.file.write_text(FILLED)
        self.assert_run(["NEXT"], "", HELP, 1)

    def test_a_damaged_file_is_explained_and_kept(self):
        for content in (b"not json", b""):
            for words in (["next"], ["next", "x"]):
                with self.subTest(content=content, words=words):
                    self.file.write_bytes(content)
                    self.assert_run(words, "", DAMAGED, 1)

    def test_the_help_text_has_the_line_for_next(self):
        self.assertIn(LINE, todo.__doc__.strip().splitlines())

    def test_the_readme_has_the_line_for_next(self):
        first_block = README.read_text().split("```bash\n")[1].split("```")[0]
        self.assertIn(LINE, first_block.splitlines())


if __name__ == "__main__":
    unittest.main()
