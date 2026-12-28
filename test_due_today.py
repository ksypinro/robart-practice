"""Setting a due date with the words today and tomorrow. Run these with: python3 -m unittest"""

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
LINES = "python3 todo.py due 1 today\npython3 todo.py due 1 tomorrow\n"
DAY = "2027-01-31"  # what the tests let todo think that today is
NEXT = "2027-02-01"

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


class DueTodayTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "todo.json"
        self.backup = self.file.with_name("todo.json.bak")

    def fill(self, *tasks):
        self.file.write_text(json.dumps(tasks))  # not laid out as the program saves it

    def state(self):
        """Every file in the folder of the list, with its content and the time it was written."""
        return {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.file.parent.iterdir()}

    def assert_run(self, words, stdout, stderr="", code=0, day=DAY):
        """Run the real program on day, and check what it prints."""
        result = subprocess.run(
            [sys.executable, "-c", FIXED, day, str(Path(todo.__file__).resolve()), *words],
            cwd=self.file.parent, capture_output=True, text=True,
            env={**os.environ, "TODO_FILE": ""},  # never the list that the person running the tests has chosen
        )
        self.assertEqual((result.stdout, result.stderr, result.returncode), (stdout, stderr, code))

    def assert_nothing_written(self, words, stdout, stderr="", code=0):
        for path in (self.file, self.backup):
            if path.exists():
                os.utime(path, (0, 0))  # long ago, so that writing the file again can't go unnoticed
        before = self.state()
        self.assert_run(words, stdout, stderr, code)
        self.assertEqual(self.state(), before)

    def test_today_saves_the_current_date_and_prints_the_whole_list(self):
        self.fill({"text": "Buy milk", "done": False}, {"text": "Call Ada", "done": False})
        self.assert_run(["due", "1", "today"], "1. [ ] Buy milk (due 2027-01-31)\n2. [ ] Call Ada\n")
        self.assertEqual(
            todo.load(self.file),
            [{"text": "Buy milk", "done": False, "due": DAY}, {"text": "Call Ada", "done": False}],
        )

    def test_tomorrow_saves_the_next_calendar_day(self):
        for day, due in (
            (DAY, NEXT), ("2027-12-31", "2028-01-01"), ("2028-02-28", "2028-02-29"), ("2027-02-28", "2027-03-01"),
        ):
            with self.subTest(day=day):
                self.fill({"text": "Buy milk", "done": False})
                self.assert_run(["due", "1", "tomorrow"], f"1. [ ] Buy milk (due {due})\n", day=day)
                self.assertEqual(todo.load(self.file), [{"text": "Buy milk", "done": False, "due": due}])

    def test_only_the_date_of_an_open_or_finished_task_changes(self):
        other = {"text": "Call Ada", "done": False}
        for word, due in (("today", DAY), ("tomorrow", NEXT)):
            for done, box in ((False, " "), (True, "x")):
                with self.subTest(word=word, done=done):
                    old = {"text": "Buy milk", "done": done, "important": True, "due": "2026-05-01"}
                    self.fill(old, other)
                    line = f"1. [{box}] ! Buy milk (due {due})\n"
                    printed = "2. [ ] Call Ada\n" + line if done else line + "2. [ ] Call Ada\n"
                    self.assert_run(["due", "1", word], printed)
                    self.assertEqual(todo.load(self.file), [{**old, "due": due}, other])

    def test_the_same_date_again_writes_nothing(self):
        for word, due in (("today", DAY), ("tomorrow", NEXT)):
            for backup in (False, True):
                with self.subTest(word=word, backup=backup):
                    self.fill({"text": "Buy milk", "done": False, "due": due})
                    if backup:
                        self.backup.write_text("[]")
                    self.assert_nothing_written(["due", "1", word], f"1. [ ] Buy milk (due {due})\n")

    def test_a_number_that_is_not_on_the_list_is_explained(self):
        self.fill({"text": "Buy milk", "done": False})
        for word in ("today", "tomorrow"):
            with self.subTest(word=word):
                self.assert_nothing_written(["due", "9", word], "", "There is no task 9\n", 1)

    def test_only_the_exact_words_count(self):
        self.assertIn(LINES, HELP)  # the help text that knows about the words
        self.fill({"text": "Buy milk", "done": False})
        for words in (["Today"], ["TOMORROW"], ["yesterday"], [" today"], ["today", "x"]):
            for number in ("1", "9"):
                with self.subTest(number=number, words=words):
                    self.assert_nothing_written(["due", number, *words], "", HELP, 1)

    def test_a_date_and_none_work_as_before(self):
        self.assertIn(LINES, HELP)  # the help text that knows about the words
        self.fill({"text": "Buy milk", "done": False})
        self.assert_run(["due", "1", NEXT], "1. [ ] Buy milk (due 2027-02-01)\n")
        self.assertEqual(todo.load(self.file), [{"text": "Buy milk", "done": False, "due": NEXT}])
        self.assert_run(["due", "1", "none"], "1. [ ] Buy milk\n")
        self.assertEqual(todo.load(self.file), [{"text": "Buy milk", "done": False}])

    def test_the_help_text_has_the_two_new_lines(self):
        self.assertIn(LINES, HELP)

    def test_the_readme_has_the_two_new_lines(self):
        first_block = README.read_text().split("```bash\n")[1].split("```")[0]
        self.assertIn(LINES, first_block)

    def test_nothing_that_was_left_out_of_the_ticket_is_a_command(self):
        self.assertIn(LINES, HELP)  # the help text that knows about the words
        self.fill({"text": "Buy milk", "done": False})
        for word in ("today", "tomorrow"):
            with self.subTest(word=word):
                self.assert_nothing_written(
                    ["add", "Mop", "--due", word], "", "A due date must be a real date like 2027-01-31\n", 1
                )
        for words in (["tomorrow"], ["due", "1", "monday"], ["due", "1", "next week"], ["due", "1", "tod"]):
            with self.subTest(words=words):
                self.assert_nothing_written(words, "", HELP, 1)


if __name__ == "__main__":
    unittest.main()
