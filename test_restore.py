"""Bringing the list back from its backup with restore. Run these with: python3 -m unittest"""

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
LINE = "python3 todo.py restore"
PARAGRAPH = (
    "`restore` brings the list back from this backup, also when the list is damaged or missing. "
    "The list from just before becomes the new backup, so a second `restore` takes the first one back."
)
NAMES = (("", "todo.json"), ("work.json", "work.json"))  # the value of TODO_FILE, and the name of the list
DAMAGED = (b"", b'[{"text": "Buy milk", "do', b"not json", b"\xff\xfe\x00")
DAMAGED_LIST = "todo.json is damaged. Move it away to start a new list\n"
# not laid out as the program saves it, so that only a true copy has the same bytes
OLD = b'[{"text": "Buy milk",  "done": false},\r\n {"text": "Call Ada", "done": false}]\n\n'
NEW = b'[{"text": "Call Ada",  "done": true}]\n\n'
SHOWN = "1. [ ] Buy milk\n2. [ ] Call Ada\n"


class RestoreTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def run_program(self, *words, value=""):
        """Run the real program in the folder of the list, as a person would."""
        return subprocess.run(
            [sys.executable, str(Path(todo.__file__).resolve()), *words],
            cwd=self.folder, capture_output=True, text=True,
            env={**os.environ, "TODO_FILE": value},  # never the list that the person running the tests has chosen
        )

    def fill(self, current, backup, name="todo.json"):
        """Leave only the list and its backup with this content. With None, there is no such file."""
        for file, content in ((self.folder / name, current), (self.folder / f"{name}.bak", backup)):
            file.unlink(missing_ok=True)
            if content is not None:
                file.write_bytes(content)

    def read(self, name):
        return (self.folder / name).read_bytes()

    def state(self):
        """Every file in the folder of the list, with its content and the time it was written."""
        return {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.folder.iterdir()}

    def assert_run(self, words, stdout, stderr="", code=0, value=""):
        result = self.run_program(*words, value=value)
        self.assertEqual((result.stdout, result.stderr, result.returncode), (stdout, stderr, code))

    def assert_refused(self, words, stderr, value=""):
        """Run the program, and check that it fails with this message and changes and creates no file."""
        before = self.state()
        self.assert_run(words, "", stderr, 1, value)
        self.assertEqual(self.state(), before)

    def test_the_example_of_the_ticket(self):
        for value, name in NAMES:
            with self.subTest(value=value):
                self.assertEqual(self.run_program("add", "Buy milk", value=value).returncode, 0)
                self.assertEqual(self.run_program("add", "Call Ada", value=value).returncode, 0)
                self.assertEqual(self.run_program("remove", "1", value=value).returncode, 0)
                self.assert_run(["restore"], SHOWN, value=value)
                self.assert_run(["list"], SHOWN, value=value)

    def test_the_whole_list_is_printed_as_list_prints_it(self):
        tasks = [
            {"text": "Water plants", "done": True},
            {"text": "Call Ada", "done": False, "important": True, "due": "2027-01-31"},
        ]
        for content, shown in (
            (json.dumps(tasks), "2. [ ] ! Call Ada (due 2027-01-31)\n1. [x] Water plants\n"),
            ("[]", "Nothing to do\n"),
        ):
            with self.subTest(content=content):
                self.fill(NEW, content.encode())
                self.assert_run(["restore"], shown)
                self.assert_run(["list"], shown)
                self.assertEqual(json.loads(self.read("todo.json")), json.loads(content))

    def test_the_list_from_before_becomes_the_backup_and_a_second_restore_takes_it_back(self):
        for value, name in NAMES:
            with self.subTest(value=value):
                self.fill(NEW, OLD, name)
                self.assert_run(["restore"], SHOWN, value=value)
                self.assertEqual(self.read(f"{name}.bak"), NEW)
                restored = self.read(name)
                self.assert_run(["restore"], "1. [x] Call Ada\n", value=value)
                self.assertEqual(json.loads(self.read(name)), json.loads(NEW))
                self.assertEqual(self.read(f"{name}.bak"), restored)

    def test_without_a_backup_nothing_is_changed_or_created(self):
        for value, name in NAMES:
            for current in (NEW, None, *DAMAGED):
                with self.subTest(value=value, current=current):
                    self.fill(current, None, name)
                    self.assert_refused(["restore"], "There is no backup\n", value)

    def test_a_folder_in_the_place_of_the_backup_is_no_backup(self):
        self.fill(NEW, None)
        (self.folder / "todo.json.bak").mkdir()
        self.assert_run(["restore"], "", "There is no backup\n", 1)
        self.assertEqual(self.read("todo.json"), NEW)

    def test_a_damaged_list_is_replaced_and_becomes_the_backup(self):
        for value, name in NAMES:
            for current in DAMAGED:
                with self.subTest(value=value, current=current):
                    self.fill(current, OLD, name)
                    self.assert_run(["restore"], SHOWN, value=value)
                    self.assertEqual(json.loads(self.read(name)), json.loads(OLD))
                    self.assertEqual(self.read(f"{name}.bak"), current)

    def test_the_other_commands_still_stop_at_a_damaged_list(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about restore
        self.fill(b"not json", OLD)
        for words in (["list"], ["add", "Buy milk"], ["remove", "1"], ["help"], ["dance"], []):
            with self.subTest(words=words):
                self.assert_refused(words, DAMAGED_LIST)

    def test_a_missing_list_is_created_and_the_backup_kept(self):
        for value, name in NAMES:
            with self.subTest(value=value):
                self.fill(None, OLD, name)
                before = self.state()[f"{name}.bak"]
                self.assert_run(["restore"], SHOWN, value=value)
                self.assertEqual(json.loads(self.read(name)), json.loads(OLD))
                self.assertEqual(self.state()[f"{name}.bak"], before)

    def test_a_damaged_backup_is_explained_and_both_files_kept(self):
        for value, name in NAMES:
            for backup in DAMAGED:
                for current in (NEW, None, b"also not json"):
                    with self.subTest(value=value, backup=backup, current=current):
                        self.fill(current, backup, name)
                        message = f"{name}.bak is damaged. The list was not changed\n"
                        self.assert_refused(["restore"], message, value)

    def test_restore_followed_by_a_word_is_a_mistake(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about restore
        for current in (NEW, None):
            for words in (["x"], ["restore"], [""], ["todo.json.bak"], ["x", "y"]):
                with self.subTest(current=current, words=words):
                    self.fill(current, OLD)
                    self.assert_refused(["restore", *words], HELP)
        self.fill(b"not json", OLD)
        self.assert_refused(["restore", "x"], DAMAGED_LIST)

    def test_the_help_text_has_the_new_line(self):
        self.assertIn(LINE, todo.__doc__.strip().splitlines())
        self.assertEqual(todo.__doc__.strip().splitlines()[-1], "python3 todo.py help")

    def test_the_readme_has_the_new_line(self):
        first_block = README.read_text().split("```bash\n")[1].split("```")[0].splitlines()
        self.assertIn(LINE, first_block)
        self.assertEqual(first_block[-1], "python3 todo.py help")

    def test_the_readme_has_the_new_paragraph(self):
        lines = README.read_text().splitlines()
        before = next(i for i, line in enumerate(lines) if line.startswith("Before each change, the old list is copied"))
        self.assertEqual(lines[before + 1:before + 3], ["", PARAGRAPH])


if __name__ == "__main__":
    unittest.main()
