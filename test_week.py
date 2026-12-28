"""Showing the tasks that are due in the next seven days with week. Run these with: python3 -m unittest"""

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
DAMAGED = "todo.json is damaged. Move it away to start a new list\n"
LINE = "python3 todo.py week"
PARAGRAPH = "`week` shows the open tasks that are due from today until six days from now."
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


def task(text, due=None, done=False):
    return {"text": text, "done": done, **({} if due is None else {"due": due})}


class WeekTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "todo.json"
        self.backup = self.file.with_name("todo.json.bak")

    def fill(self, *tasks):
        self.file.write_text(json.dumps(tasks))

    def state(self):
        """Every file in the folder of the list, with its content and the time it was written."""
        return {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.file.parent.iterdir()}

    def assert_run(self, words, stdout, stderr="", code=0, day=DAY):
        """Run the program on day, and check what it prints and that it changes and creates no file."""
        for path in (self.file, self.backup):
            if path.exists():
                os.utime(path, (0, 0))  # long ago, so that writing the file again can't go unnoticed
        before = self.state()
        result = subprocess.run(
            [sys.executable, "-c", FIXED, day, str(Path(todo.__file__).resolve()), *words],
            cwd=self.file.parent, capture_output=True, text=True,
            env={**os.environ, "TODO_FILE": ""},  # never the list that the person running the tests has chosen
        )
        self.assertEqual((result.stdout, result.stderr, result.returncode), (stdout, stderr, code))
        self.assertEqual(self.state(), before)

    def test_only_tasks_due_from_today_until_six_days_from_now_are_printed(self):
        days = [
            "2027-01-30", "2027-01-31", "2027-02-01", "2027-02-02", "2027-02-03",
            "2027-02-04", "2027-02-05", "2027-02-06", "2027-02-07", "2028-02-01",
        ]
        self.fill(*(task(f"Task {day}", day) for day in days))
        printed = "".join(f"{i}. [ ] Task {day} (due {day})\n" for i, day in enumerate(days, 1) if 2 <= i <= 8)
        self.assert_run(["week"], printed)

    def test_finished_tasks_and_tasks_without_a_real_date_are_left_out(self):
        wrong = ["soon", "", "20270201", "2027-2-1", "2027-02-30", "2027-02-01\n", 20270201, 1, True, ["2027-02-01"], {}]
        self.fill(
            task("Finished", DAY, done=True),
            task("No date"),
            {"text": "Null", "done": False, "due": None},
            *({"text": "Wrong", "done": False, "due": due} for due in wrong),
        )
        self.assert_run(["week"], "Nothing due this week\n")
        self.fill(task("Buy milk", "soon"), task("Call Ada", DAY))
        self.assert_run(["week"], "2. [ ] Call Ada (due 2027-01-31)\n")

    def test_the_tasks_are_printed_as_list_prints_them_and_in_its_order(self):
        self.fill(task("Call Ada", "2027-02-06"), {**task("Buy milk", DAY), "important": True})
        printed = "1. [ ] Call Ada (due 2027-02-06)\n2. [ ] ! Buy milk (due 2027-01-31)\n"
        self.assert_run(["week"], printed)
        self.assert_run(["list"], printed)

    def test_without_such_a_task_nothing_is_due(self):
        none_this_week = json.dumps([task("Buy milk"), task("Call Ada", "2027-01-30"), task("Mop", "2027-02-07")])
        for content in (None, "[]", none_this_week):
            with self.subTest(content=content):
                if content is not None:
                    self.file.write_text(content)
                self.assert_run(["week"], "Nothing due this week\n")

    def test_a_word_after_week_is_a_mistake(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about week
        for content in (None, json.dumps([task("Call Ada", DAY)])):
            if content is not None:
                self.file.write_text(content)
            for words in (["x"], ["1"], [""], ["week"], ["x", "y"]):
                with self.subTest(content=content, words=words):
                    self.assert_run(["week", *words], "", HELP, 1)

    def test_a_damaged_file_is_explained_and_kept(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about week
        self.backup.write_text("[]")
        for content in (b"not json", b""):
            with self.subTest(content=content):
                self.file.write_bytes(content)
                self.assert_run(["week"], "", DAMAGED, 1)

    def test_the_list_and_its_backup_are_left_alone(self):
        self.fill(task("Call Ada", DAY))
        self.backup.write_text("[]")
        self.assert_run(["week"], "1. [ ] Call Ada (due 2027-01-31)\n")
        self.assert_run(["week", "x"], "", HELP, 1)

    def test_the_help_text_has_the_new_line(self):
        self.assertIn(LINE, todo.__doc__.strip().splitlines())

    def test_the_readme_has_the_new_line(self):
        first_block = README.read_text().split("```bash\n")[1].split("```")[0]
        self.assertIn(LINE, first_block.splitlines())

    def test_the_readme_has_the_new_paragraph(self):
        self.assertIn(PARAGRAPH, README.read_text().split("\n\n"))


if __name__ == "__main__":
    unittest.main()
