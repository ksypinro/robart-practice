"""Renaming a tag in every task that has it with rename. Run these with: python3 -m unittest"""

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
LINE = 'python3 todo.py rename "#home" "#house"'
PARAGRAPH = (
    '`rename "#home" "#house"` changes a tag in every task that has it, open and finished. '
    "If other tasks already have the new tag, the two groups become one."
)
TOO_LONG = "A task can have at most 200 characters\n"


def task(text, done=False, **more):
    return {"text": text, "done": done, **more}


class RenameTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "todo.json"
        self.backup = self.file.with_name("todo.json.bak")

    def fill(self, *tasks):
        self.file.write_text(json.dumps(tasks))  # not laid out as the program saves it

    def saved(self):
        return json.loads(self.file.read_text())

    def texts(self):
        return [t["text"] for t in self.saved()]

    def run_program(self, *words):
        """Run the real program in the folder of the list, as a person would."""
        return subprocess.run(
            [sys.executable, str(Path(todo.__file__).resolve()), *words],
            cwd=self.file.parent, capture_output=True, text=True, stdin=subprocess.DEVNULL,  # nobody can answer
            env={**os.environ, "TODO_FILE": ""},  # never the list that the person running the tests has chosen
        )

    def state(self):
        """Every file in the folder of the list, with its content and the time it was written."""
        return {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.file.parent.iterdir()}

    def assert_output(self, words, stdout, stderr="", code=0):
        result = self.run_program(*words)
        self.assertEqual((result.stdout, result.stderr, result.returncode), (stdout, stderr, code))

    def assert_run(self, words, stdout, stderr="", code=0):
        """Like assert_output, and check that no file is changed or created."""
        for path in self.file.parent.iterdir():
            os.utime(path, (0, 0))  # long ago, so that writing a file again can't go unnoticed
        before = self.state()
        self.assert_output(words, stdout, stderr, code)
        self.assertEqual(self.state(), before)

    def test_the_example_of_the_ticket(self):
        self.fill(task("Mop #home", done=True), task("Call Ada"), task("Cook #home"))
        self.assert_output(["rename", "#home", "#house"], "2. [ ] Call Ada\n3. [ ] Cook #house\n1. [x] Mop #house\n")
        self.assertEqual(self.texts(), ["Mop #house", "Call Ada", "Cook #house"])

    def test_the_old_tag_is_found_as_list_finds_it_and_the_new_one_is_saved_as_typed(self):
        self.fill(task("#Home"), task("#HOME #homework #home. a#home home"))
        todo.main(["rename", "#hOmE", "#House"], self.file)
        self.assertEqual(self.texts(), ["#House", "#House #homework #home. a#home home"])
        todo.main(["rename", "#house", "#HOUSE"], self.file)
        self.assertEqual(self.texts(), ["#HOUSE", "#HOUSE #homework #home. a#home home"])

    def test_every_place_is_renamed_and_everything_else_stays(self):
        self.fill(
            task("  #home  a\n#home\r\n\t#home #home \n#home  ", important=True, due="2027-01-31"),
            task("Call  Ada "),
            task("#home", done=True, important=True),
        )
        todo.main(["rename", "#home", "#x"], self.file)
        self.assertEqual(self.saved(), [
            task("  #x  a\n#x\r\n\t#home #x \n#x  ", important=True, due="2027-01-31"),  # a tab is part of a word
            task("Call  Ada "),
            task("#x", done=True, important=True),
        ])

    def test_two_tags_become_one_without_a_question(self):
        self.fill(task("Mop #home #house"), task("Dust #house"), task("Cook #home"))
        self.assert_output(
            ["rename", "#home", "#house"],
            "1. [ ] Mop #house #house\n2. [ ] Dust #house\n3. [ ] Cook #house\n",
        )
        self.assertEqual(self.texts(), ["Mop #house #house", "Dust #house", "Cook #house"])

    def test_without_the_old_tag_nothing_is_found_and_no_file_is_touched(self):
        for content in (None, "[]", json.dumps([task("Do #homework #house"), task("Call Ada", done=True)])):
            with self.subTest(content=content):
                if content is not None:
                    self.file.write_text(content)
                self.assert_run(["rename", "#home", "#house"], "Nothing found\n")

    def test_one_restore_brings_all_old_texts_back(self):
        old = [task("Mop #home", done=True), task("Cook #Home")]
        self.fill(*old)
        before = self.file.read_bytes()
        todo.main(["rename", "#home", "#house"], self.file)
        self.assertEqual(self.backup.read_bytes(), before)
        todo.main(["restore"], self.file)
        self.assertEqual(self.saved(), old)

    def test_without_a_changed_text_nothing_is_written(self):
        self.fill(task("Mop #home", done=True), task("Cook #home"))
        shown = "2. [ ] Cook #home\n1. [x] Mop #home\n"
        self.assert_run(["rename", "#HOME", "#home"], shown)
        self.backup.write_text("[]")
        self.assert_run(["rename", "#home", "#home"], shown)

    def test_anything_but_two_tags_is_a_mistake(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about rename
        wrong = [[], ["#home"], ["#home", "#house", "#work"], ["#home", "#house", "#work", "#job"]]
        for word in ("home", "#", "", "#my home", "#home "):
            wrong += [[word, "#house"], ["#home", word]]
        for content in (None, json.dumps([task("Mop #home #work")])):
            if content is not None:
                self.file.write_text(content)
            for words in wrong:
                with self.subTest(content=content, words=words):
                    self.assert_run(["rename", *words], "", HELP, 1)

    def test_a_changed_text_can_have_200_characters_but_not_more(self):
        fits = "a" * 193 + " #home"  # 200 characters with #house
        self.fill(task("#home"), task("a" + fits, done=True))
        self.assert_run(["rename", "#home", "#house"], "", TOO_LONG, 1)
        self.fill(task(fits), task("b" * 300), task("c" * 300 + " #house"))
        self.assertEqual(self.run_program("rename", "#home", "#house").returncode, 0)
        self.assertEqual(self.texts(), ["a" * 193 + " #house", "b" * 300, "c" * 300 + " #house"])

    def test_two_open_tasks_must_not_get_the_same_text(self):
        message = '"Mop #house" is already on the list\n'
        for first, second in (("Mop #home", "MOP #House"), ("Mop #house", "mop #home")):
            with self.subTest(first=first):
                self.fill(task(first), task("Call Ada"), task(second))
                shown = first.replace("#home", "#house")
                self.assert_run(["rename", "#home", "#house"], "", message.replace("Mop #house", shown), 1)
        self.fill(task("Mop #home #house"), task("Mop #house #home"))
        self.assert_run(["rename", "#home", "#house"], "", message.replace("#house", "#house #house"), 1)

    def test_finished_tasks_and_texts_that_were_the_same_before_are_no_problem(self):
        self.fill(
            task("Mop #home", done=True), task("Mop #house"), task("Mop #home", done=True),
            task("Cook #home"), task("COOK #Home"),
        )
        self.assertEqual(self.run_program("rename", "#home", "#house").returncode, 0)
        self.assertEqual(self.texts(), ["Mop #house"] * 3 + ["Cook #house", "COOK #house"])

    def test_too_long_is_said_before_already_on_the_list(self):
        self.fill(task("Mop #home"), task("Mop #house"), task("a" * 194 + " #home"))
        self.assert_run(["rename", "#home", "#house"], "", TOO_LONG, 1)

    def test_the_help_text_has_the_new_line(self):
        self.assertIn(LINE, todo.__doc__.strip().splitlines())

    def test_the_readme_has_the_new_line(self):
        first_block = README.read_text().split("```bash\n")[1].split("```")[0]
        self.assertIn(LINE, first_block.splitlines())

    def test_the_readme_has_the_new_paragraph(self):
        self.assertIn(PARAGRAPH, README.read_text().split("\n\n"))


if __name__ == "__main__":
    unittest.main()
