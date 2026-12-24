"""Changing the text of a task. Run these with: python3 -m unittest"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import todo


class EditTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "todo.json"
        for text in ("Buy milk", "Call Ada", "Water plants"):
            self.run_todo("add", text)
        self.run_todo("done", "3")

    def run_todo(self, *words):
        return todo.main(list(words), self.file)

    def run_program(self, *words):
        """Run the real program in the folder of the list, as a person would."""
        return subprocess.run(
            [sys.executable, str(Path(todo.__file__).resolve()), *words],
            cwd=self.file.parent, capture_output=True, text=True,
            env={**os.environ, "TODO_FILE": ""},  # never the list that the person running the tests has chosen
        )

    def assert_refused(self, message, *words):
        before = self.file.read_bytes()
        result = self.run_program("edit", *words)
        self.assertEqual((result.stdout, result.stderr, result.returncode), ("", message + "\n", 1))
        self.assertEqual(self.file.read_bytes(), before)

    def test_the_text_is_replaced_and_the_list_is_shown(self):
        expected = "1. [ ] Buy bread\n2. [ ] Call Ada\n3. [x] Water plants"
        result = self.run_program("edit", "1", "Buy bread")
        self.assertEqual((result.stdout, result.stderr, result.returncode), (expected + "\n", "", 0))
        self.assertEqual(self.run_todo("list"), expected)

    def test_a_finished_task_stays_finished_in_its_place(self):
        expected = "1. [ ] Buy milk\n2. [ ] Call Ada\n3. [x] Water flowers"
        self.assertEqual(self.run_todo("edit", "3", "Water flowers"), expected)
        self.assertEqual(self.run_todo("list"), expected)

    def test_spaces_around_the_new_text_are_removed(self):
        self.run_todo("edit", "1", "  Buy bread  ")
        self.assertEqual(todo.load(self.file)[0], {"text": "Buy bread", "done": False})

    def test_a_missing_task_is_explained_and_nothing_changes(self):
        for number in ("9", "4", "0"):
            for text in ("Buy bread", "", "   ", "Call Ada"):
                with self.subTest(number=number, text=text):
                    self.assert_refused(f"There is no task {number}", number, text)

    def test_an_empty_text_is_refused_and_nothing_changes(self):
        for text in ("", "   "):
            with self.subTest(text=text):
                self.assert_refused("A task needs some text", "1", text)

    def test_the_text_of_another_open_task_is_refused_and_nothing_changes(self):
        for number in ("1", "3"):
            with self.subTest(number=number):
                self.assert_refused('"Call Ada" is already on the list', number, "  call ADA ")

    def test_the_text_of_the_task_itself_or_of_a_finished_one_is_allowed(self):
        self.run_todo("edit", "1", "BUY MILK")
        self.run_todo("edit", "2", "water plants")
        self.assertEqual([task["text"] for task in todo.load(self.file)], ["BUY MILK", "water plants", "Water plants"])

    def test_anything_but_a_number_and_one_text_shows_the_help_text(self):
        for words in ([], ["1"], ["x", "Buy bread"], ["-1", "Buy bread"], ["²", "Buy bread"], ["1", "Buy", "bread"]):
            with self.subTest(words=words):
                self.assert_refused(todo.__doc__.strip(), *words)

    def test_the_help_text_and_the_readme_show_an_example(self):
        readme = Path(todo.__file__).resolve().parent / "README.md"
        for text in (todo.__doc__, readme.read_text()):
            self.assertIn('python3 todo.py edit 1 "Buy bread"\n', text)


if __name__ == "__main__":
    unittest.main()
