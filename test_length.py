"""The longest text of a new task. Run these with: python3 -m unittest"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import todo

MESSAGE = "A task can have at most 200 characters"
LONGEST = "x" * 200
TOO_LONG = "x" * 201
DUE = "2027-01-31"
ENDINGS = ([], ["--due", DUE])


class LengthTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "todo.json"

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

    def assert_refused(self, message, *words):
        before = self.state()
        result = self.run_program(*words)
        self.assertEqual((result.stdout, result.stderr, result.returncode), ("", message + "\n", 1))
        self.assertEqual(self.state(), before)

    def test_a_text_of_201_or_more_characters_is_refused(self):
        for content in (None, '[{"text": "Buy milk", "done": false}]'):
            if content is not None:
                self.file.write_text(content)
            for text in (TOO_LONG, "x" * 5000):
                for ending in ENDINGS:
                    with self.subTest(content=content, length=len(text), ending=ending):
                        self.assert_refused(MESSAGE, "add", text, *ending)

    def test_a_text_of_exactly_200_characters_is_added(self):
        for ending, shown in zip(ENDINGS, ("", f" (due {DUE})")):
            with self.subTest(ending=ending):
                self.file.unlink(missing_ok=True)
                result = self.run_program("add", LONGEST, *ending)
                self.assertEqual(
                    (result.stdout, result.stderr, result.returncode), (f"1. [ ] {LONGEST}{shown}\n", "", 0)
                )
                self.assertEqual(todo.load(self.file)[0]["text"], LONGEST)

    def test_spaces_inside_count_and_spaces_around_do_not(self):
        for inside in (" ", "\n"):
            with self.subTest(inside=inside):
                self.assert_refused(MESSAGE, "add", "x" * 100 + inside + "x" * 100)
        for number, inside in enumerate((" ", "\n"), 1):
            with self.subTest(inside=inside):
                text = "x" * 100 + inside + "x" * 99
                self.run_todo("add", f"  \n\t{text} \n  ")
                self.assertEqual(todo.load(self.file)[number - 1]["text"], text)
        self.run_todo("add", f"   {'é' * 200}   ")  # characters, not bytes
        self.assertEqual(todo.load(self.file)[-1]["text"], "é" * 200)

    def test_a_wrong_ending_comes_first_and_the_length_before_a_duplicate(self):
        self.file.write_text(json.dumps([{"text": TOO_LONG, "done": False}]))
        self.assert_refused("A due date must be a real date like 2027-01-31", "add", TOO_LONG, "--due", "2027-02-30")
        for ending in ENDINGS:
            with self.subTest(ending=ending):
                self.assert_refused(MESSAGE, "add", TOO_LONG, *ending)

    def test_edit_refuses_a_text_of_201_characters(self):
        self.run_todo("add", "Buy milk")
        self.assert_refused(MESSAGE, "edit", "1", TOO_LONG)
        self.assert_refused(MESSAGE, "edit", "1", f"  {TOO_LONG}  ")
        self.assert_refused("There is no task 9", "edit", "9", TOO_LONG)

    def test_edit_saves_200_characters_without_the_spaces_around_them(self):
        self.run_todo("add", "Buy milk")
        self.assertEqual(self.run_todo("edit", "1", f"  {LONGEST}  "), f"1. [ ] {LONGEST}")
        self.assertEqual(todo.load(self.file), [{"text": LONGEST, "done": False}])

    def test_a_longer_task_already_in_the_file_works_as_before(self):
        self.file.write_text(json.dumps([{"text": TOO_LONG, "done": False}]))
        long, done = f"1. [ ] {TOO_LONG}", f"1. [x] {TOO_LONG}"
        steps = (
            (["list"], long),
            (["list", "--open"], long),
            (["next"], long),
            (["count"], "1 open, 0 done"),
            (["find", "xxx"], long),
            (["done", "1"], done),
            (["undo", "1"], long),
            (["add", "Buy milk"], f"{long}\n2. [ ] Buy milk"),
            (["edit", "2", "Buy bread"], f"{long}\n2. [ ] Buy bread"),
            (["remove", "2"], long),
        )
        for words, expected in steps:
            with self.subTest(words=words):
                self.assertEqual(self.run_todo(*words), expected)
                self.assertEqual(todo.load(self.file)[0]["text"], TOO_LONG)
        self.assertEqual(self.run_todo("remove", "1"), "Nothing to do")

    def test_a_longer_task_can_be_changed_with_the_other_commands(self):
        self.file.write_text(json.dumps([{"text": TOO_LONG, "done": False}, {"text": "Call Ada", "done": False}]))
        for words in (["star", "1"], ["due", "1", DUE], ["due", "1", "none"], ["move", "1", "2"]):
            with self.subTest(words=words):
                self.assertIn(TOO_LONG, self.run_todo(*words))
        self.assertIn("2. [ ] ! Buy milk", self.run_todo("edit", "2", "Buy milk"))

    def test_the_readme_names_the_limit(self):
        readme = (Path(todo.__file__).resolve().parent / "README.md").read_text()
        between = readme.split("\n```\n", 1)[1].split("\nSet `TODO_FILE`")[0]
        self.assertIn("With `add` and `edit`, a task can have at most 200 characters. Spaces around the text don't count. "
                      "Longer tasks that are already in the list still work.", between.splitlines())


if __name__ == "__main__":
    unittest.main()
