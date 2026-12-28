"""Showing only the finished tasks with list --done. Run these with: python3 -m unittest"""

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
LINE = "python3 todo.py list --done"


def task(text, done=False, **more):
    return {"text": text, "done": done, **more}


class ListDoneTest(unittest.TestCase):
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

    def test_only_finished_tasks_are_printed_as_list_prints_them_and_in_that_order(self):
        self.fill(
            task("Water\nplants", done=True, important=True, due="2027-01-31"),
            task("Call Ada", important=True),
            task("Buy milk", done=True),
            task("Pay rent", due="2026-05-01"),
            task("Mop #home", done=True, due="2026-01-01"),
        )
        finished = "1. [x] ! Water\nplants (due 2027-01-31)\n3. [x] Buy milk\n5. [x] Mop #home (due 2026-01-01)\n"
        self.assert_run(["list"], "2. [ ] ! Call Ada\n4. [ ] Pay rent (due 2026-05-01)\n" + finished)
        self.assert_run(["list", "--done"], finished)

    def test_the_example_of_the_ticket(self):
        self.fill(
            task("Buy milk", done=True),
            task("Call Ada"),
            task("Water plants", done=True, important=True, due="2027-01-31"),
        )
        finished = "1. [x] Buy milk\n3. [x] ! Water plants (due 2027-01-31)\n"
        self.assert_run(["list"], "2. [ ] Call Ada\n" + finished)
        self.assert_run(["list", "--done"], finished)

    def test_without_a_finished_task_nothing_is_found(self):
        for content in (None, "[]", json.dumps([task("Buy milk"), task("Call Ada")])):
            with self.subTest(content=content):
                if content is not None:
                    self.file.write_text(content)
                self.assert_run(["list", "--done"], "Nothing found\n")

    def test_no_file_is_changed_or_created(self):
        self.assert_run(["list", "--done"], "Nothing found\n")
        self.assertEqual(self.state(), {})
        self.fill(task("Buy milk", done=True))
        self.assert_run(["list", "--done"], "1. [x] Buy milk\n")
        self.assertEqual(list(self.state()), ["todo.json"])  # no backup
        backup = self.file.with_name("todo.json.bak")
        backup.write_text("[]")
        self.assert_run(["list", "--done"], "1. [x] Buy milk\n")

    def test_other_words_and_spellings_are_a_mistake(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about list --done
        self.fill(task("Buy milk #home", done=True), task("Call Ada"))
        wrong = (
            ["list", "--done", "x"], ["list", "--done", "--open"], ["list", "--open", "--done"],
            ["list", "--done", "#home"], ["list", "#home", "--done"], ["list", "--done", "--done"],
            ["list", "--done", "--by-due"], ["list", "--by-due", "--done"], ["list", "--done", ""],
            ["list", "--DONE"], ["list", "done"], ["list", "-d"], ["find", "milk", "--done"], ["count", "--done"],
        )
        for words in wrong:
            with self.subTest(words=words):
                self.assert_run(words, "", HELP, 1)

    def test_a_damaged_file_is_explained_and_kept(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about list --done
        for content in (b"not json", b"", b"\xff\xfe\x00"):
            with self.subTest(content=content):
                self.file.write_bytes(content)
                self.assert_run(["list", "--done"], "", "todo.json is damaged. Move it away to start a new list\n", 1)

    def test_the_other_lists_print_the_same_as_before(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about list --done
        self.fill(task("Mop #home", done=True), task("Call Ada"), task("Cook #home", due="2027-01-31"))
        self.assert_run(["list"], "2. [ ] Call Ada\n3. [ ] Cook #home (due 2027-01-31)\n1. [x] Mop #home\n")
        self.assert_run(["list", "--open"], "2. [ ] Call Ada\n3. [ ] Cook #home (due 2027-01-31)\n")
        self.assert_run(["list", "--by-due"], "3. [ ] Cook #home (due 2027-01-31)\n2. [ ] Call Ada\n")
        self.assert_run(["list", "#home"], "3. [ ] Cook #home (due 2027-01-31)\n1. [x] Mop #home\n")

    def test_the_help_text_has_the_new_line(self):
        self.assertIn(LINE, todo.__doc__.strip().splitlines())

    def test_the_readme_has_the_new_line(self):
        first_block = README.read_text().split("```bash\n")[1].split("```")[0]
        self.assertIn(LINE, first_block.splitlines())


if __name__ == "__main__":
    unittest.main()
