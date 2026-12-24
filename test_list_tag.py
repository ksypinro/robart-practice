"""Showing the tasks with one tag with list "#home". Run these with: python3 -m unittest"""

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
LINE = 'python3 todo.py list "#home"'
SENTENCE = (
    '`list "#home"` shows only the tasks with this tag, open and finished. '
    "Keep the quotes: without them, many terminals ignore everything after the `#`, and you see the whole list."
)


def task(text, done=False, **more):
    return {"text": text, "done": done, **more}


class ListTagTest(unittest.TestCase):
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

    def test_the_example_of_the_ticket(self):
        self.fill(
            task("Water plants #home", done=True),
            task("Call Ada"),
            task("Mop the floor #home", due="2027-01-31"),
        )
        self.assert_run(
            ["list"],
            "2. [ ] Call Ada\n3. [ ] Mop the floor #home (due 2027-01-31)\n1. [x] Water plants #home\n",
        )
        self.assert_run(["list", "#home"], "3. [ ] Mop the floor #home (due 2027-01-31)\n1. [x] Water plants #home\n")

    def test_the_mark_of_an_important_task_is_shown(self):
        self.fill(task("Mop #home", important=True))
        self.assertEqual(self.run_todo("list", "#home"), "1. [ ] ! Mop #home")

    def test_capital_letters_make_no_difference_as_with_tags(self):
        self.fill(task("Mop #Home"), task("Dust #HOME"), task("Cook #home"), task("#ÄRGER"))
        self.assertEqual(self.run_todo("tags"), "#home 3\n#ärger 1")
        for word in ("#home", "#Home", "#HOME"):
            with self.subTest(word=word):
                self.assertEqual(self.run_todo("list", word), "1. [ ] Mop #Home\n2. [ ] Dust #HOME\n3. [ ] Cook #home")
        self.assertEqual(self.run_todo("list", "#ärger"), "4. [ ] #ÄRGER")

    def test_only_the_whole_word_is_the_tag(self):
        self.fill(
            task("#homework"),
            task("a#home"),
            task("#home."),
            task("home"),
            task("one\n#home\r\ntwo"),
        )
        self.assertEqual(self.run_todo("list", "#home"), "5. [ ] one\n#home\r\ntwo")

    def test_without_such_a_task_nothing_is_found(self):
        contents = (None, "[]", json.dumps([task("Do #homework"), task("Call Ada", done=True)]))
        for content in contents:
            with self.subTest(content=content):
                if content is not None:
                    self.file.write_text(content)
                self.assert_run(["list", "#home"], "Nothing found\n")

    def test_the_list_file_is_not_changed_or_created(self):
        self.assert_run(["list", "#home"], "Nothing found\n")
        self.assertFalse(self.file.exists())
        self.fill(task("Mop #home"))
        self.assert_run(["list", "#home"], "1. [ ] Mop #home\n")

    def test_other_words_after_list_are_a_mistake(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about list with a tag
        wrong = (
            ["home"], ["#"], [""], ["#home "], ["#home #work"],
            ["#home", "--open"], ["#home", "--by-due"], ["#home", "#work"], ["--open", "#home"],
        )
        for content in (None, json.dumps([task("Mop #home #work")])):
            if content is not None:
                self.file.write_text(content)
            for words in wrong:
                with self.subTest(content=content, words=words):
                    self.assert_run(["list", *words], "", HELP, 1)

    def test_the_other_commands_print_the_same_as_before(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about list with a tag
        self.fill(task("Mop #Home", done=True), task("Call Ada"), task("Cook #home", due="2027-01-31"))
        self.assert_run(["list"], "2. [ ] Call Ada\n3. [ ] Cook #home (due 2027-01-31)\n1. [x] Mop #Home\n")
        self.assert_run(["list", "--open"], "2. [ ] Call Ada\n3. [ ] Cook #home (due 2027-01-31)\n")
        self.assert_run(["list", "--by-due"], "3. [ ] Cook #home (due 2027-01-31)\n2. [ ] Call Ada\n")
        self.assert_run(["tags"], "#home 1\n")

    def test_the_help_text_has_the_new_line(self):
        self.assertIn(LINE, todo.__doc__.strip().splitlines())

    def test_the_readme_has_the_new_line(self):
        first_block = README.read_text().split("```bash\n")[1].split("```")[0]
        self.assertIn(LINE, first_block.splitlines())

    def test_the_readme_explains_list_with_a_tag(self):
        self.assertIn(SENTENCE, README.read_text().splitlines())


if __name__ == "__main__":
    unittest.main()
