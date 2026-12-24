"""Printing the help text with help. Run these with: python3 -m unittest"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import todo

README = Path(todo.__file__).resolve().parent / "README.md"
HELP = todo.__doc__.strip() + "\n"
FILLED = '[{"text": "Buy milk", "done": false}, {"text": "Call Ada", "done": true}]'


class HelpTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "todo.json"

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

    def assert_run(self, words, stdout, stderr, code):
        """Run the program, and check what it prints and that it leaves every file as it is."""
        before = self.state()
        result = self.run_program(*words)
        self.assertEqual((result.stdout, result.stderr, result.returncode), (stdout, stderr, code))
        self.assertEqual(self.state(), before)

    def test_help_prints_the_help_text(self):
        self.assert_run(["help"], HELP, "", 0)

    def test_the_help_text_has_the_new_line_last(self):
        self.assertEqual(
            todo.__doc__.strip().splitlines(),
            [
                "A small to-do list for the terminal.",
                "",
                'python3 todo.py add "Buy milk"',
                'python3 todo.py add "Buy milk" --due 2027-01-31',
                'python3 todo.py edit 1 "Buy bread"',
                "python3 todo.py list",
                "python3 todo.py list --open",
                "python3 todo.py count",
                "python3 todo.py find milk",
                "python3 todo.py done 1",
                "python3 todo.py done 1 3",
                "python3 todo.py undo 1",
                "python3 todo.py remove 1",
                "python3 todo.py help",
            ],
        )

    def test_help_is_the_same_with_any_list_and_changes_nothing(self):
        for content in (None, "[]", FILLED):
            with self.subTest(content=content):
                if content is not None:
                    self.file.write_text(content)
                self.assert_run(["help"], HELP, "", 0)

    def test_a_damaged_file_is_explained_and_kept(self):
        for content in (b"not json", b""):
            with self.subTest(content=content):
                self.file.write_bytes(content)
                self.assert_run(["help"], "", "todo.json is damaged. Move it away to start a new list\n", 1)

    def test_help_followed_by_a_word_is_a_mistake(self):
        self.file.write_text(FILLED)
        for word in ("add", "help", ""):
            with self.subTest(word=word):
                self.assert_run(["help", word], "", HELP, 1)

    def test_no_command_and_an_unknown_one_are_still_mistakes(self):
        self.file.write_text(FILLED)
        for words in ([], ["dance"], ["HELP"], ["--help"], ["-h"]):
            with self.subTest(words=words):
                self.assert_run(words, "", HELP, 1)

    def test_the_readme_has_the_new_line_last(self):
        first_block = README.read_text().split("```bash\n")[1].split("```")[0]
        self.assertEqual(
            first_block.splitlines(),
            [
                'python3 todo.py add "Buy milk"',
                'python3 todo.py add "Buy milk" --due 2027-01-31',
                'python3 todo.py edit 1 "Buy bread"',
                "python3 todo.py list --open",
                "python3 todo.py count",
                "python3 todo.py find milk",
                "python3 todo.py undo 1",
                "python3 todo.py remove 1",
                "python3 todo.py help",
            ],
        )


if __name__ == "__main__":
    unittest.main()
