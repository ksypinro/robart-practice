"""Finding tasks by a word. Run these with: python3 -m unittest"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import todo


class FindTest(unittest.TestCase):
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

    def fill(self, *texts):
        for text in texts:
            self.run_todo("add", text)

    def assert_prints(self, words, expected):
        result = self.run_program(*words)
        self.assertEqual((result.stdout, result.stderr, result.returncode), (expected + "\n", "", 0))

    def test_matching_tasks_are_shown_as_list_shows_them(self):
        self.fill("Buy milk", "Call Ada", "Drink the milkshake", "Milk the cow")
        self.run_todo("done", "1")
        self.assert_prints(["find", "milk"], "3. [ ] Drink the milkshake\n4. [ ] Milk the cow\n1. [x] Buy milk")

    def test_the_number_is_the_one_in_the_full_list_also_after_a_line_break(self):
        self.fill("Shop:\nbread", "Call Ada", "Buy\nmilk", "More milk")
        self.assert_prints(["find", "milk"], "3. [ ] Buy\nmilk\n4. [ ] More milk")
        self.assert_prints(["find", "shop"], "1. [ ] Shop:\nbread")

    def test_capital_letters_make_no_difference(self):
        self.fill("Buy MILK", "Straße fegen")
        self.assert_prints(["find", "Milk"], "1. [ ] Buy MILK")
        self.assert_prints(["find", "STRASSE"], "2. [ ] Straße fegen")

    def test_spaces_inside_the_searched_text_count(self):
        self.fill("Buy milk", "Buy  milk", "Buymilk")
        self.assert_prints(["find", "buy milk"], "1. [ ] Buy milk")
        self.assert_prints(["find", "buy  milk"], "2. [ ] Buy  milk")
        self.assert_prints(["find", " milk"], "1. [ ] Buy milk\n2. [ ] Buy  milk")

    def test_no_match_or_an_empty_list_finds_nothing(self):
        for content in (None, "[]"):
            with self.subTest(content=content):
                if content is not None:
                    self.file.write_text(content)
                self.assert_prints(["find", "milk"], "Nothing found")
        self.fill("Call Ada")
        self.assert_prints(["find", "milk"], "Nothing found")

    def assert_fails(self, words, message):
        result = self.run_program(*words)
        self.assertEqual((result.stdout, result.stderr, result.returncode), ("", message + "\n", 1))

    def test_only_spaces_asks_for_some_text(self):
        self.fill("Buy milk")
        for text in (" ", "   ", ""):
            with self.subTest(text=text):
                self.assert_fails(["find", text], "Search for some text")

    def test_no_word_or_several_words_show_the_help_text(self):
        self.fill("Buy milk")
        for words in ([], ["buy", "milk"], ["a", "b", "c"]):
            with self.subTest(words=words):
                self.assert_fails(["find", *words], todo.__doc__.strip())

    def test_the_help_text_and_the_readme_show_an_example(self):
        readme = Path(todo.__file__).resolve().parent / "README.md"
        for text in (todo.__doc__, readme.read_text()):
            self.assertIn("python3 todo.py find milk\n", text)

    def test_find_changes_and_creates_no_file(self):
        self.run_program("find", "milk")
        self.assertEqual(list(self.file.parent.iterdir()), [])
        self.fill("Buy milk")
        before = (self.file.read_bytes(), self.file.stat().st_mtime_ns)
        self.assert_prints(["find", "milk"], "1. [ ] Buy milk")
        self.assertEqual((self.file.read_bytes(), self.file.stat().st_mtime_ns), before)


if __name__ == "__main__":
    unittest.main()
