"""Choosing the list file with TODO_FILE. Run these with: python3 -m unittest"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROGRAM = Path(__file__).resolve().parent / "todo.py"


class FileTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def run_todo(self, value, *words):
        """Run the program in an empty folder. The value None leaves TODO_FILE unset."""
        env = {name: old for name, old in os.environ.items() if name != "TODO_FILE"}
        if value is not None:
            env["TODO_FILE"] = value
        command = [sys.executable, str(PROGRAM), *words]
        return subprocess.run(command, cwd=self.folder, env=env, capture_output=True, text=True)

    def files(self):
        return sorted(path.name for path in self.folder.iterdir())

    def test_every_command_uses_the_chosen_file(self):
        self.assertEqual(self.run_todo("work.json", "add", "Buy milk").stdout, "1. [ ] Buy milk\n")
        self.assertEqual(self.run_todo("work.json", "done", "1").stdout, "1. [x] Buy milk\n")
        self.assertEqual(self.run_todo("work.json", "list").stdout, "1. [x] Buy milk\n")
        self.assertEqual(self.files(), ["work.json", "work.json.bak"])

    def test_the_value_is_used_exactly_as_it_is(self):
        self.run_todo(" ~$HOME.json ", "add", "Buy milk")
        self.assertEqual(self.files(), [" ~$HOME.json "])

    def test_a_path_may_name_a_folder(self):
        (self.folder / "lists").mkdir()
        for value in ("lists/relative.json", str(self.folder / "lists" / "absolute.json")):
            with self.subTest(value=value):
                self.run_todo(value, "add", "Buy milk")
                self.assertTrue((self.folder / "lists" / Path(value).name).exists())

    def test_unset_or_empty_means_todo_json(self):
        for value in (None, ""):
            with self.subTest(value=value):
                self.run_todo(value, "add", "Buy milk")
                self.assertEqual(self.files(), ["todo.json"])
                (self.folder / "todo.json").unlink()

    def test_a_missing_file_is_an_empty_list(self):
        self.assertEqual(self.run_todo("work.json", "list").stdout, "Nothing to do\n")
        self.assertEqual(self.files(), [])

    def test_a_missing_folder_is_explained(self):
        result = self.run_todo("no/such/work.json", "add", "Buy milk")
        self.assertEqual((result.returncode, result.stdout), (1, ""))
        self.assertEqual(result.stderr, "There is no folder no/such\n")
        self.assertEqual(self.files(), [])


if __name__ == "__main__":
    unittest.main()
