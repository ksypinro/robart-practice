"""Showing the overdue tasks with overdue. Run these with: python3 -m unittest"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import todo

README = Path(todo.__file__).resolve().parent / "README.md"
HELP = todo.__doc__.strip() + "\n"
DAMAGED = "todo.json is damaged. Move it away to start a new list\n"
LINE = "python3 todo.py overdue"
PAST = "2000-01-01"  # before every day on which the tests can run
FUTURE = "9999-12-31"  # after every such day


def on(day):
    """Let todo think that today is day, written as YYYY-MM-DD."""
    class Fixed(date):
        @classmethod
        def today(cls):
            return cls.fromisoformat(day)

    return mock.patch.object(todo, "date", Fixed)


def task(text, due=None, done=False):
    return {"text": text, "done": done, **({} if due is None else {"due": due})}


class OverdueTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "todo.json"

    def fill(self, *tasks):
        self.file.write_text(json.dumps(tasks))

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

    def test_only_open_tasks_due_before_today_are_printed(self):
        self.fill(
            task("Yesterday", "2027-01-30"),
            task("Today", "2027-01-31"),
            task("Tomorrow", "2027-02-01"),
            task("Finished", "2027-01-30", done=True),
            task("No date"),
            task("Last year", "2026-12-31"),
        )
        with on("2027-01-31"):
            self.assertEqual(
                self.run_todo("overdue"),
                "1. [ ] Yesterday (due 2027-01-30)\n6. [ ] Last year (due 2026-12-31)",
            )

    def test_a_task_keeps_its_number_and_looks_as_in_list(self):
        self.fill(task("Pay rent", "2027-01-31"), task("Call Ada", "2026-05-01"))
        with on("2027-01-31"):
            self.assertEqual(self.run_todo("overdue"), "2. [ ] Call Ada (due 2026-05-01)")

    def test_the_order_and_the_mark_are_those_of_list(self):
        self.fill(
            task("Finished", PAST, done=True),
            task("Pay rent", "2001-01-01"),
            {**task("Call Ada", PAST), "important": True},
        )
        self.assert_run(
            ["overdue"], "2. [ ] Pay rent (due 2001-01-01)\n3. [ ] ! Call Ada (due 2000-01-01)\n", "", 0
        )

    def test_without_an_overdue_task_nothing_is_overdue(self):
        none_late = json.dumps([task("Buy milk"), task("Call Ada", FUTURE), task("Pay rent", PAST, done=True)])
        for content in (None, "[]", none_late):
            with self.subTest(content=content):
                if content is not None:
                    self.file.write_text(content)
                self.assert_run(["overdue"], "Nothing overdue\n", "", 0)

    def test_a_due_date_that_is_no_real_date_is_left_out(self):
        wrong = ["soon", "", "2000-02-30", "20000101", "2000-1-1", "2000-01-01\n", "0000-01-01", 20000101, True, [PAST]]
        for due in [*wrong, None]:
            with self.subTest(due=due):
                self.fill({"text": "Buy milk", "done": False, "due": due})
                self.assert_run(["overdue"], "Nothing overdue\n", "", 0)
        self.fill(task("Buy milk", "soon"), task("Call Ada", PAST))
        self.assert_run(["overdue"], "2. [ ] Call Ada (due 2000-01-01)\n", "", 0)

    def test_a_word_after_overdue_is_a_mistake(self):
        for content in (None, json.dumps([task("Call Ada", PAST)])):
            if content is not None:
                self.file.write_text(content)
            for words in (["x"], [""], ["1"], ["overdue"], ["x", "y"]):
                with self.subTest(content=content, words=words):
                    self.assert_run(["overdue", *words], "", HELP, 1)

    def test_a_damaged_file_is_explained_and_kept(self):
        for content in (b"not json", b""):
            for words in (["overdue"], ["overdue", "x"], ["overdue", ""]):
                with self.subTest(content=content, words=words):
                    self.file.write_bytes(content)
                    self.assert_run(words, "", DAMAGED, 1)

    def test_the_help_text_has_the_new_line(self):
        self.assertIn(LINE, todo.__doc__.strip().splitlines())

    def test_the_readme_has_the_new_line(self):
        first_block = README.read_text().split("```bash\n")[1].split("```")[0]
        self.assertIn(LINE, first_block.splitlines())


if __name__ == "__main__":
    unittest.main()
