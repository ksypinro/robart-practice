"""Showing only the open tasks with list --open. Run these with: python3 -m unittest"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import todo

README = Path(todo.__file__).resolve().parent / "README.md"


class OpenTest(unittest.TestCase):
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

    def fill(self):
        self.run_todo("add", "Buy milk")
        self.run_todo("add", "Call Ada", "--due", "2026-05-01")
        self.run_todo("add", "Water plants")
        self.run_todo("done", "1")

    def state(self):
        """Every file in the folder of the list, with its content and the time it was written."""
        return {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.file.parent.iterdir()}

    def assert_prints(self, words, expected):
        result = self.run_program(*words)
        self.assertEqual((result.stdout, result.stderr, result.returncode), (expected + "\n", "", 0))

    def assert_fails(self, words, message):
        before = self.state()
        result = self.run_program(*words)
        self.assertEqual((result.stdout, result.stderr, result.returncode), ("", message + "\n", 1))
        self.assertEqual(self.state(), before)

    def test_only_open_tasks_are_printed_as_list_prints_them(self):
        self.run_todo("add", "Pay rent", "--due", "2027-01-31")
        self.run_todo("add", "Buy milk")
        self.run_todo("add", "Call Ada", "--due", "2026-05-01")
        self.run_todo("add", "Water\nplants")
        self.run_todo("done", "2")
        self.assert_prints(
            ["list", "--open"], "1. [ ] Pay rent (due 2027-01-31)\n3. [ ] Call Ada (due 2026-05-01)\n4. [ ] Water\nplants"
        )

    def test_each_task_keeps_its_number(self):
        self.fill()
        self.assert_prints(["list", "--open"], "2. [ ] Call Ada (due 2026-05-01)\n3. [ ] Water plants")

    def test_without_an_open_task_there_is_nothing_to_do(self):
        finished = '[{"text": "Buy milk", "done": true}, {"text": "Call Ada", "done": true}]'
        for content in (None, "[]", finished):
            with self.subTest(content=content):
                if content is not None:
                    self.file.write_text(content)
                self.assert_prints(["list", "--open"], "Nothing to do")

    def test_no_file_is_changed_or_created(self):
        self.assertEqual(self.run_program("list", "--open").returncode, 0)
        self.assertEqual(self.state(), {})
        self.fill()
        before = self.state()
        self.assertEqual(self.run_program("list", "--open").returncode, 0)
        self.assertEqual(self.state(), before)

    def test_other_words_after_list_show_the_help_text(self):
        self.fill()
        for words in (["open"], ["--OPEN"], ["--open", "x"], ["--open", "--open"], [""]):
            with self.subTest(words=words):
                self.assert_fails(["list", *words], todo.__doc__.strip())

    def test_a_damaged_file_is_explained_and_kept(self):
        for content in (b"not json", b"", b"\xff\xfe\x00"):
            with self.subTest(content=content):
                self.file.write_bytes(content)
                self.assert_fails(["list", "--open"], "todo.json is damaged. Move it away to start a new list")

    def test_list_alone_still_shows_every_task(self):
        self.assert_prints(["list"], "Nothing to do")
        self.fill()
        self.assert_prints(["list"], "2. [ ] Call Ada (due 2026-05-01)\n3. [ ] Water plants\n1. [x] Buy milk")

    def test_the_help_text_has_the_new_line_after_list(self):
        self.assertIn("\npython3 todo.py list\npython3 todo.py list --open\n", todo.__doc__)

    def test_the_readme_has_the_new_line_before_count(self):
        first_block = README.read_text().split("```bash\n")[1].split("```")[0]
        self.assertIn("python3 todo.py list --open\npython3 todo.py count\n", first_block)

    def test_other_commands_print_and_save_as_before(self):
        self.fill()
        rest = "3. [ ] Water plants\n1. [x] Buy milk"
        self.assert_prints(["count"], "2 open, 1 done")
        self.assert_prints(["find", "milk"], "1. [x] Buy milk")
        self.assert_prints(["edit", "2", "Call Bob"], "2. [ ] Call Bob (due 2026-05-01)\n" + rest)
        self.assert_prints(["undo", "1"], "1. [ ] Buy milk\n2. [ ] Call Bob (due 2026-05-01)\n3. [ ] Water plants")
        self.assert_prints(["done", "1"], "2. [ ] Call Bob (due 2026-05-01)\n" + rest)
        self.assert_prints(["remove", "2"], "2. [ ] Water plants\n1. [x] Buy milk")
        self.assert_prints(["add", "Feed cat"], "2. [ ] Water plants\n3. [ ] Feed cat\n1. [x] Buy milk")
        self.assertEqual(
            todo.load(self.file),
            [
                {"text": "Buy milk", "done": True},
                {"text": "Water plants", "done": False},
                {"text": "Feed cat", "done": False},
            ],
        )

    def test_what_is_left_out_is_still_refused(self):
        self.fill()
        for words in (["list", "--done"], ["list", "-o"], ["find", "milk", "--open"], ["count", "--open"]):
            with self.subTest(words=words):
                self.assert_fails(words, todo.__doc__.strip())


if __name__ == "__main__":
    unittest.main()
