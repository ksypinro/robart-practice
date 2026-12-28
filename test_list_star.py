"""Showing only the important tasks with list --star. Run these with: python3 -m unittest"""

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
LINE = "python3 todo.py list --star"


def task(text, done=False, **more):
    return {"text": text, "done": done, **more}


class ListStarTest(unittest.TestCase):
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

    def test_only_important_tasks_open_and_finished_are_printed(self):
        self.fill(
            task("Buy milk", done=True, important=True),
            task("Call Ada"),
            task("Water plants", important=True),
            task("! Pay rent"),  # the text starts with the mark, but the task is not important
            task("Mop", done=True),
        )
        self.assert_run(["list", "--star"], "3. [ ] ! Water plants\n1. [x] ! Buy milk\n")

    def test_lines_numbers_and_order_are_those_of_list(self):
        self.fill(
            task("Water\nplants", done=True, important=True, due="2027-01-31"),
            task("Call Ada"),
            task("Buy milk", important=True),
            task("Cook", done=True),
            task("Pay rent", important=True, due="2026-05-01"),
            task("Mop #home", done=True, important=True),
        )
        opened = "3. [ ] ! Buy milk\n5. [ ] ! Pay rent (due 2026-05-01)\n"
        finished = "1. [x] ! Water\nplants (due 2027-01-31)\n", "6. [x] ! Mop #home\n"
        self.assert_run(["list"], "2. [ ] Call Ada\n" + opened + finished[0] + "4. [x] Cook\n" + finished[1])
        self.assert_run(["list", "--star"], opened + "".join(finished))

    def test_the_example_of_the_ticket(self):
        self.fill(
            task("Buy milk", done=True, important=True),
            task("Call Ada"),
            task("Water plants", important=True, due="2027-01-31"),
        )
        important = "3. [ ] ! Water plants (due 2027-01-31)\n1. [x] ! Buy milk\n"
        self.assert_run(["list"], "2. [ ] Call Ada\n" + important)
        self.assert_run(["list", "--star"], important)

    def test_without_an_important_task_nothing_is_found(self):
        for content in (None, "[]", json.dumps([task("Buy milk"), task("Call Ada", done=True)])):
            with self.subTest(content=content):
                if content is not None:
                    self.file.write_text(content)
                self.assert_run(["list", "--star"], "Nothing found\n")

    def test_no_file_is_changed_or_created(self):
        self.assert_run(["list", "--star"], "Nothing found\n")
        self.assertEqual(self.state(), {})
        self.fill(task("Buy milk", important=True))
        self.assert_run(["list", "--star"], "1. [ ] ! Buy milk\n")
        self.assertEqual(list(self.state()), ["todo.json"])  # no backup
        self.file.with_name("todo.json.bak").write_text("[]")
        self.assert_run(["list", "--star"], "1. [ ] ! Buy milk\n")

    def test_other_words_and_spellings_are_a_mistake(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about list --star
        self.fill(task("Buy milk #home", important=True), task("Call Ada", done=True))
        wrong = (
            ["list", "--star", "x"], ["list", "--star", "--open"], ["list", "--open", "--star"],
            ["list", "--star", "#home"], ["list", "--STAR"], ["list", "star"], ["list", "#home", "--star"],
            ["list", "--star", "--star"], ["list", "--star", ""], ["find", "milk", "--star"], ["count", "--star"],
        )
        for words in wrong:
            with self.subTest(words=words):
                self.assert_run(words, "", HELP, 1)

    def test_a_damaged_file_is_explained_and_kept(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about list --star
        for content in (b"not json", b"", b"\xff\xfe\x00"):
            with self.subTest(content=content):
                self.file.write_bytes(content)
                self.assert_run(["list", "--star"], "", "todo.json is damaged. Move it away to start a new list\n", 1)

    def test_the_help_text_has_the_new_line(self):
        self.assertIn(LINE, todo.__doc__.strip().splitlines())

    def test_the_readme_has_the_new_line(self):
        first_block = README.read_text().split("```bash\n")[1].split("```")[0]
        self.assertIn(LINE, first_block.splitlines())

    def test_the_other_commands_behave_as_before(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about list --star
        self.fill(task("Mop #home", done=True, important=True), task("Call Ada"), task("Cook #home", due="2027-01-31"))
        opened = "2. [ ] Call Ada\n3. [ ] Cook #home (due 2027-01-31)\n"
        self.assert_run(["list"], opened + "1. [x] ! Mop #home\n")
        self.assert_run(["list", "--open"], opened)
        self.assert_run(["list", "--done"], "1. [x] ! Mop #home\n")
        self.assert_run(["list", "--by-due"], "3. [ ] Cook #home (due 2027-01-31)\n2. [ ] Call Ada\n")
        self.assert_run(["list", "#home"], "3. [ ] Cook #home (due 2027-01-31)\n1. [x] ! Mop #home\n")
        self.assertEqual(
            self.run_program("star", "2").stdout,
            "2. [ ] ! Call Ada\n3. [ ] Cook #home (due 2027-01-31)\n1. [x] ! Mop #home\n",
        )
        self.assertEqual(self.run_program("add", "Pay rent", "--star").returncode, 0)
        saved = json.loads(self.file.read_text())
        self.assertEqual((saved[1], saved[3]), (task("Call Ada", important=True), task("Pay rent", important=True)))

    def test_what_the_ticket_leaves_out_is_not_there(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about list --star
        self.fill(task("Call Ada #home"), task("Buy milk", important=True))
        for words in (["list", "-s"], ["list", "--important"], ["list", "--star", "--done"],
                      ["list", "--done", "--star"], ["list", "--star", "--by-due"]):
            with self.subTest(words=words):
                self.assert_run(words, "", HELP, 1)
        self.assert_run(["list"], "1. [ ] Call Ada #home\n2. [ ] ! Buy milk\n")  # important ones are not moved up
        self.assert_run(["next"], "1. [ ] Call Ada #home\n")


if __name__ == "__main__":
    unittest.main()
