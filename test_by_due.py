"""Showing the open tasks by due date with list --by-due. Run these with: python3 -m unittest"""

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
LINE = "python3 todo.py list --by-due"


def task(text, due=None, done=False):
    return {"text": text, "done": done, **({} if due is None else {"due": due})}


class ByDueTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "todo.json"

    def fill(self, *tasks):
        self.file.write_text(json.dumps(tasks))  # not laid out as the program saves it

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

    def assert_run(self, words, stdout, stderr="", code=0):
        """Run the program, and check what it prints and that it changes and creates no file."""
        if self.file.exists():
            os.utime(self.file, (0, 0))  # long ago, so that writing the file again can't go unnoticed
        before = self.state()
        result = self.run_program(*words)
        self.assertEqual((result.stdout, result.stderr, result.returncode), (stdout, stderr, code))
        self.assertEqual(self.state(), before)

    def test_dated_tasks_come_first_the_earliest_at_the_top_and_only_open_ones(self):
        self.fill(
            task("No date"),
            task("Far", "9999-12-31"),
            task("Finished", "2000-01-01", done=True),
            task("Next month", "2027-02-01"),
            task("Finished without date", done=True),
            task("Overdue", "2001-01-01"),
            task("Next year", "2028-01-01"),
        )
        self.assertEqual(
            self.run_todo("list", "--by-due"),
            "6. [ ] Overdue (due 2001-01-01)\n4. [ ] Next month (due 2027-02-01)\n"
            "7. [ ] Next year (due 2028-01-01)\n2. [ ] Far (due 9999-12-31)\n1. [ ] No date",
        )

    def test_equal_dates_and_tasks_without_one_stay_in_the_order_of_list(self):
        self.fill(
            task("Zoe"),
            task("Water plants", "2027-01-31"),
            task("Mop"),
            task("Buy milk", "2027-01-31"),
            task("Ask Ada"),
            task("Call Bob", "2027-01-31"),
        )
        self.assertEqual(
            self.run_todo("list", "--by-due"),
            "2. [ ] Water plants (due 2027-01-31)\n4. [ ] Buy milk (due 2027-01-31)\n"
            "6. [ ] Call Bob (due 2027-01-31)\n1. [ ] Zoe\n3. [ ] Mop\n5. [ ] Ask Ada",
        )

    def test_each_task_is_printed_as_list_prints_it(self):
        self.fill(
            {**task("Call Ada"), "important": True},
            task("Water\nplants", "2027-02-01"),
            {**task("Pay rent", "2027-01-31"), "important": True},
        )
        listed = self.run_todo("list")
        self.assertEqual(
            self.run_todo("list", "--by-due"),
            "3. [ ] ! Pay rent (due 2027-01-31)\n2. [ ] Water\nplants (due 2027-02-01)\n1. [ ] ! Call Ada",
        )
        for line in ("1. [ ] ! Call Ada", "2. [ ] Water\nplants (due 2027-02-01)", "3. [ ] ! Pay rent (due 2027-01-31)"):
            self.assertIn(line, listed)

    def test_the_example_of_the_ticket(self):
        self.fill(
            task("Call Ada"),
            task("Buy milk", "2027-01-31"),
            task("Pay rent", "2026-05-01"),
            task("Water plants", "2026-01-01", done=True),
        )
        self.assert_run(
            ["list"],
            "1. [ ] Call Ada\n2. [ ] Buy milk (due 2027-01-31)\n3. [ ] Pay rent (due 2026-05-01)\n"
            "4. [x] Water plants (due 2026-01-01)\n",
        )
        self.assert_run(
            ["list", "--by-due"],
            "3. [ ] Pay rent (due 2026-05-01)\n2. [ ] Buy milk (due 2027-01-31)\n1. [ ] Call Ada\n",
        )

    def test_without_an_open_task_there_is_nothing_to_do(self):
        for content in (None, "[]", json.dumps([task("Buy milk", "2027-01-31", done=True), task("Mop", done=True)])):
            with self.subTest(content=content):
                if content is not None:
                    self.file.write_text(content)
                self.assert_run(["list", "--by-due"], "Nothing to do\n")

    def test_a_word_after_by_due_is_a_mistake(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about --by-due
        for content in (None, json.dumps([task("Call Ada", "2027-01-31")])):
            if content is not None:
                self.file.write_text(content)
            for word in ("--open", "x", "--by-due", ""):
                with self.subTest(content=content, word=word):
                    self.assert_run(["list", "--by-due", word], "", HELP, 1)

    def test_the_list_file_is_not_changed_or_created(self):
        self.assert_run(["list", "--by-due"], "Nothing to do\n")
        self.assertFalse(self.file.exists())
        self.fill(task("Call Ada"), task("Pay rent", "2026-05-01"))
        self.assert_run(["list", "--by-due"], "2. [ ] Pay rent (due 2026-05-01)\n1. [ ] Call Ada\n")

    def test_the_help_text_has_the_new_line(self):
        self.assertIn(LINE, todo.__doc__.strip().splitlines())
        self.assertEqual(todo.__doc__.strip().splitlines()[-1], "python3 todo.py help")

    def test_the_readme_has_the_new_line(self):
        first_block = README.read_text().split("```bash\n")[1].split("```")[0]
        self.assertIn(LINE, first_block.splitlines())
        self.assertEqual(first_block.splitlines()[-1], "python3 todo.py help")

    def test_list_and_list_open_keep_their_order_afterwards(self):
        self.fill(task("Call Ada"), task("Mop", done=True), task("Pay rent", "2026-05-01"))
        self.run_todo("list", "--by-due")
        self.assertEqual(self.run_todo("list"), "1. [ ] Call Ada\n3. [ ] Pay rent (due 2026-05-01)\n2. [x] Mop")
        self.assertEqual(self.run_todo("list", "--open"), "1. [ ] Call Ada\n3. [ ] Pay rent (due 2026-05-01)")

    def test_by_due_cannot_be_combined_with_open(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about --by-due
        self.fill(task("Call Ada"))
        self.assert_run(["list", "--open", "--by-due"], "", HELP, 1)


if __name__ == "__main__":
    unittest.main()
