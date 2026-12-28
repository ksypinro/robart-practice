"""Showing the tasks that are due today with today. Run these with: python3 -m unittest"""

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
LINE = "python3 todo.py today"
DAY = "2027-01-31"  # what the tests let todo think that today is

# Runs the real program, but with the day in the first argument as the current date
FIXED = """
import datetime, runpy, sys

class Fixed(datetime.date):
    @classmethod
    def today(cls):
        return cls.fromisoformat(day)

day, program = sys.argv[1:3]
datetime.date = Fixed
sys.argv = sys.argv[2:]
runpy.run_path(program, run_name="__main__")
"""


def on(day):
    """Let todo think that today is day, written as YYYY-MM-DD."""
    class Fixed(date):
        @classmethod
        def today(cls):
            return cls.fromisoformat(day)

    return mock.patch.object(todo, "date", Fixed)


def task(text, due=None, done=False):
    return {"text": text, "done": done, **({} if due is None else {"due": due})}


class TodayTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "todo.json"
        self.backup = self.file.with_name("todo.json.bak")

    def fill(self, *tasks):
        self.file.write_text(json.dumps(tasks))

    def run_todo(self, *words):
        return todo.main(list(words), self.file)

    def state(self):
        """Every file in the folder of the list, with its content and the time it was written."""
        return {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.file.parent.iterdir()}

    def assert_run(self, words, stdout, stderr, code):
        """Run the program on DAY, and check what it prints and that it changes and creates no file."""
        for path in (self.file, self.backup):
            if path.exists():
                os.utime(path, (0, 0))  # long ago, so that writing the file again can't go unnoticed
        before = self.state()
        result = subprocess.run(
            [sys.executable, "-c", FIXED, DAY, str(Path(todo.__file__).resolve()), *words],
            cwd=self.file.parent, capture_output=True, text=True,
            env={**os.environ, "TODO_FILE": ""},  # never the list that the person running the tests has chosen
        )
        self.assertEqual((result.stdout, result.stderr, result.returncode), (stdout, stderr, code))
        self.assertEqual(self.state(), before)

    def test_only_open_tasks_due_on_the_current_date_are_printed(self):
        self.fill(
            task("Yesterday", "2027-01-30"),
            task("Today", "2027-01-31"),
            task("Tomorrow", "2027-02-01"),
            task("Finished", "2027-01-31", done=True),
            task("No date"),
            task("Last year", "2026-01-31"),
        )
        for day, printed in (
            ("2027-01-31", "2. [ ] Today (due 2027-01-31)"),
            ("2027-02-01", "3. [ ] Tomorrow (due 2027-02-01)"),
        ):
            with self.subTest(day=day), on(day):
                self.assertEqual(self.run_todo("today"), printed)

    def test_the_tasks_are_printed_as_list_prints_them(self):
        self.fill(
            task("Buy milk", DAY),
            task("Call Ada", "2027-01-30"),
            {**task("Pay rent", DAY), "important": True},
            task("Mop", DAY, done=True),
        )
        self.assert_run(["today"], "1. [ ] Buy milk (due 2027-01-31)\n3. [ ] ! Pay rent (due 2027-01-31)\n", "", 0)

    def test_without_a_task_due_today_nothing_is_due(self):
        none_today = json.dumps([
            task("Buy milk"), task("Call Ada", "2027-01-30"), task("Mop", "2027-02-01"), task("Pay rent", DAY, True),
        ])
        for content in (None, "[]", none_today):
            with self.subTest(content=content):
                if content is not None:
                    self.file.write_text(content)
                self.assert_run(["today"], "Nothing due today\n", "", 0)

    def test_a_due_date_that_is_no_real_date_is_left_out(self):
        wrong = ["soon", "", "20270131", "2027-1-31", "2027-01-31\n", " 2027-01-31", 20270131, True, [DAY], {}]
        for due in [*wrong, None]:
            with self.subTest(due=due):
                self.fill({"text": "Buy milk", "done": False, "due": due})
                self.assert_run(["today"], "Nothing due today\n", "", 0)
        self.fill(task("Buy milk", "soon"), task("Call Ada", DAY))
        self.assert_run(["today"], "2. [ ] Call Ada (due 2027-01-31)\n", "", 0)

    def test_a_word_after_today_is_a_mistake(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about today
        for content in (None, json.dumps([task("Call Ada", DAY)])):
            if content is not None:
                self.file.write_text(content)
            for words in (["x"], [""], ["today"], ["x", "y"]):
                with self.subTest(content=content, words=words):
                    self.assert_run(["today", *words], "", HELP, 1)

    def test_a_damaged_file_is_explained_and_kept(self):
        self.backup.write_text("[]")
        for content in (b"not json", b""):
            for words in (["today"], ["today", "x"], ["today", ""]):
                with self.subTest(content=content, words=words):
                    self.file.write_bytes(content)
                    self.assert_run(words, "", DAMAGED, 1)

    def test_a_backup_that_is_there_is_left_alone(self):
        self.fill(task("Call Ada", DAY))
        self.backup.write_text("[]")
        self.assert_run(["today"], "1. [ ] Call Ada (due 2027-01-31)\n", "", 0)
        self.assert_run(["today", "x"], "", HELP, 1)

    def test_the_help_text_has_the_new_line(self):
        self.assertIn(LINE, todo.__doc__.strip().splitlines())

    def test_the_readme_has_the_new_line(self):
        first_block = README.read_text().split("```bash\n")[1].split("```")[0]
        self.assertIn(LINE, first_block.splitlines())

    def test_overdue_and_by_due_print_as_before(self):
        self.fill(task("Buy milk", DAY), task("Call Ada", "2027-01-30"))
        self.assert_run(["overdue"], "2. [ ] Call Ada (due 2027-01-30)\n", "", 0)
        self.assert_run(
            ["list", "--by-due"], "2. [ ] Call Ada (due 2027-01-30)\n1. [ ] Buy milk (due 2027-01-31)\n", "", 0
        )

    def test_nothing_that_was_left_out_of_the_ticket_is_a_command(self):
        self.fill(task("Buy milk", DAY))
        for words in (["today", "2027-01-31"], ["today", "#home"], ["today", "--star"], ["tomorrow"]):
            with self.subTest(words=words):
                self.assert_run(words, "", HELP, 1)
        self.assert_run(["due", "1", "today"], "1. [ ] Buy milk (due 2027-01-31)\n", "", 0)
        self.assert_run(
            ["add", "Mop", "--due", "today"], "", "A due date must be a real date like 2027-01-31\n", 1
        )


if __name__ == "__main__":
    unittest.main()
