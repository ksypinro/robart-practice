"""Counting the tasks with one tag with count "#home". Run these with: python3 -m unittest"""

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
LINE = 'python3 todo.py count "#home"'
PARAGRAPH = '`count "#home"` counts only the tasks with this tag, open and finished.'
DAMAGED = "todo.json is damaged. Move it away to start a new list\n"


def task(text, done=False, **more):
    return {"text": text, "done": done, **more}


class CountTagTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "todo.json"
        self.backup = self.file.with_name("todo.json.bak")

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
        for path in self.file.parent.iterdir():
            os.utime(path, (0, 0))  # long ago, so that writing a file again can't go unnoticed
        before = self.state()
        result = self.run_program(*words)
        self.assertEqual((result.stdout, result.stderr, result.returncode), (stdout, stderr, code))
        self.assertEqual(self.state(), before)

    def test_the_example_of_the_ticket(self):
        self.fill(task("Mop #home"), task("Cook #home"), task("Call Ada"), task("Dust #home", done=True))
        self.assert_run(["count", "#home"], "2 open, 1 done\n")

    def test_it_counts_the_tasks_that_list_shows(self):
        self.fill(
            task("Mop #Home"),
            task("Dust #HOME", done=True),
            task("#home and #home again"),
            task("one\n#home\r\ntwo", done=True),
            task("#homework"),
            task("a#home", done=True),
            task("#home."),
            task("home"),
            task("#ÄRGER"),
        )
        for word in ("#home", "#Home", "#HOME"):
            with self.subTest(word=word):
                self.assert_run(["count", word], "2 open, 2 done\n")
        for word in ("#home", "#homework", "#home.", "#ärger", "#work"):
            with self.subTest(word=word):
                shown = self.run_todo("list", word)
                self.assertEqual(
                    self.run_todo("count", word), f"{shown.count('[ ]')} open, {shown.count('[x]')} done"
                )

    def test_without_such_a_task_both_numbers_are_zero(self):
        contents = (None, "[]", json.dumps([task("Do #homework"), task("Call Ada", done=True)]))
        for content in contents:
            with self.subTest(content=content):
                if content is not None:
                    self.file.write_text(content)
                self.assert_run(["count", "#home"], "0 open, 0 done\n")

    def test_other_words_after_count_are_a_mistake(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about count with a tag
        wrong = (
            ["home"], ["#"], [""], ["#home "], ["#home #work"],
            ["#home", "#work"], ["#home", "--open"], ["--open", "#home"],
        )
        for content in (None, json.dumps([task("Mop #home #work")])):
            if content is not None:
                self.file.write_text(content)
            for words in wrong:
                with self.subTest(content=content, words=words):
                    self.assert_run(["count", *words], "", HELP, 1)

    def test_a_damaged_file_is_explained_and_kept(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about count with a tag
        for content in (b"not json", b""):
            with self.subTest(content=content):
                self.file.write_bytes(content)
                self.assert_run(["count", "#home"], "", DAMAGED, 1)

    def test_neither_the_list_nor_the_backup_is_changed_or_created(self):
        self.assert_run(["count", "#home"], "0 open, 0 done\n")
        self.assertEqual(self.state(), {})
        self.fill(task("Mop #home"))
        self.assert_run(["count", "#home"], "1 open, 0 done\n")
        self.assertFalse(self.backup.exists())
        self.backup.write_text(json.dumps([task("Dust #home", done=True)]))
        self.assert_run(["count", "#home"], "1 open, 0 done\n")

    def test_the_help_text_has_the_new_line(self):
        self.assertIn(LINE, todo.__doc__.strip().splitlines())

    def test_the_readme_has_the_new_line(self):
        first_block = README.read_text().split("```bash\n")[1].split("```")[0]
        self.assertIn(LINE, first_block.splitlines())

    def test_the_readme_explains_count_with_a_tag(self):
        self.assertIn(f"\n\n{PARAGRAPH}\n\n", README.read_text())

    def test_the_other_commands_print_and_save_the_same_as_before(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about count with a tag
        self.fill(task("Mop #Home", done=True), task("Call Ada"), task("Cook #home"))
        self.assert_run(["count"], "2 open, 1 done\n")
        self.assert_run(["list"], "2. [ ] Call Ada\n3. [ ] Cook #home\n1. [x] Mop #Home\n")
        self.assertEqual(self.run_todo("done", "2"), "3. [ ] Cook #home\n1. [x] Mop #Home\n2. [x] Call Ada")
        self.assertEqual(
            json.loads(self.file.read_text()),
            [task("Mop #Home", done=True), task("Call Ada", done=True), task("Cook #home")],
        )

    def test_what_the_change_does_not_include(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about count with a tag
        self.fill(task("Mop #home", done=True), task("Do #homework #work"))
        self.assert_run(["progress", "#home"], "[##########] 100%\n")
        self.assert_run(["find", "#home"], "2. [ ] Do #homework #work\n1. [x] Mop #home\n")
        self.assert_run(["tags"], "#homework 1\n#work 1\n")
        self.assert_run(["list", "#home"], "1. [x] Mop #home\n")


if __name__ == "__main__":
    unittest.main()
