"""The backup of the list from before the last change. Run these with: python3 -m unittest"""

import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import todo

PROGRAM = Path(todo.__file__).resolve()
MESSAGE = "The list can't be saved"
PARAGRAPH = (
    "Before each change, the old list is copied to a file with `.bak` behind its name, such as `todo.json.bak`. "
    "It replaces the backup before it. If the backup can't be written, the list isn't changed."
)
# one call of each command that writes the list, for the list that write() makes
WRITING = (
    ["add", "Water plants"], ["add", "Water plants", "--due", "2027-01-31"], ["edit", "1", "Buy bread"],
    ["due", "1", "2027-02-01"], ["done", "1"], ["done", "all"], ["undo", "2"], ["remove", "1"], ["star", "1"],
    ["move", "2", "1"], ["import", "tasks.txt"],
)


class BackupTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name).resolve()
        self.file = self.folder / "todo.json"
        self.backup = self.folder / "todo.json.bak"

    def run_program(self, *words, value=""):
        """Run the real program in the folder of the list, as a person would."""
        return subprocess.run(
            [sys.executable, str(PROGRAM), *words], cwd=self.folder, capture_output=True, text=True,
            env={**os.environ, "TODO_FILE": value},
        )

    def write(self, file=None):
        """Write a list in a way that the program would not, so that only a true copy has the same bytes."""
        content = b'[{"text": "Buy milk",  "done": false},\r\n {"text": "Call Ada", "done": true}]\n\n'
        (file or self.file).write_bytes(content)
        return content

    def files(self):
        return sorted(path.name for path in self.folder.iterdir())

    def state(self):
        return {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.folder.iterdir()}

    def test_every_command_that_writes_first_copies_the_old_file_byte_for_byte(self):
        (self.folder / "tasks.txt").write_text("Water plants\n")
        for value, name in (("", "todo.json"), ("work.json", "work.json")):
            for words in WRITING:
                with self.subTest(value=value, words=words):
                    before = self.write(self.folder / name)
                    result = self.run_program(*words, value=value)
                    self.assertEqual((result.stderr, result.returncode), ("", 0))
                    self.assertNotEqual((self.folder / name).read_bytes(), before)
                    self.assertEqual((self.folder / f"{name}.bak").read_bytes(), before)
        self.assertEqual(self.files(), ["tasks.txt", "todo.json", "todo.json.bak", "work.json", "work.json.bak"])

    def test_there_is_only_one_backup_and_each_change_replaces_it(self):
        self.run_program("add", "Buy milk")
        self.assertEqual(self.files(), ["todo.json"])
        for words, texts in ((["add", "Call Ada"], ["Buy milk"]), (["done", "1"], ["Buy milk", "Call Ada"])):
            before = self.file.read_bytes()
            self.run_program(*words)
            self.assertEqual(self.files(), ["todo.json", "todo.json.bak"])
            self.assertEqual(self.backup.read_bytes(), before)
            self.assertEqual(json.loads(before), [{"text": text, "done": False} for text in texts])

    def test_a_command_that_does_not_write_the_list_leaves_the_backup_alone(self):
        (self.folder / "empty.txt").write_text("\n")
        commands = (
            (["list"], 0), (["list", "--open"], 0), (["list", "--by-due"], 0), (["list", "#home"], 0), (["next"], 0),
            (["count"], 0), (["overdue"], 0), (["tags"], 0), (["find", "milk"], 0), (["export", "tasks.md"], 0),
            (["help"], 0), (["due", "1", "none"], 0), (["import", "empty.txt"], 0),
            (["add", " "], 1), (["add", "Buy milk"], 1), (["done", "9"], 1), (["dance"], 1),
        )
        for old_backup in (None, b"an older backup"):
            self.write()
            if old_backup:
                self.backup.write_bytes(old_backup)
            for words, code in commands:
                with self.subTest(old_backup=old_backup, words=words):
                    (self.folder / "tasks.md").unlink(missing_ok=True)
                    before = self.state()
                    self.assertEqual(self.run_program(*words).returncode, code)
                    after = self.state()
                    after.pop("tasks.md", None)
                    self.assertEqual(after, before)
        self.write()
        self.backup.unlink()
        self.run_program("done", "all")  # they are not all done yet, so this one writes
        self.assertTrue(self.backup.exists())
        self.backup.unlink()
        self.assertEqual(self.run_program("done", "all").returncode, 0)
        self.assertFalse(self.backup.exists())

    def test_a_folder_in_the_place_of_the_backup_is_explained_and_the_list_kept(self):
        (self.folder / "tasks.txt").write_text("Water plants\n")
        before = self.write()
        self.backup.mkdir()
        for words in WRITING:
            with self.subTest(words=words):
                result = self.run_program(*words)
                self.assertEqual((result.stdout, result.stderr, result.returncode), ("", MESSAGE + "\n", 1))
                self.assertEqual(self.file.read_bytes(), before)
                self.assertEqual(self.files(), ["tasks.txt", "todo.json", "todo.json.bak"])

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root may write everywhere")
    def test_a_write_protected_backup_is_explained_and_both_files_kept(self):
        before = self.write()
        self.backup.write_bytes(b"an older backup")
        self.backup.chmod(0o444)
        self.addCleanup(self.backup.chmod, 0o644)
        result = self.run_program("done", "1")
        self.assertEqual((result.stdout, result.stderr, result.returncode), ("", MESSAGE + "\n", 1))
        self.assertEqual((self.file.read_bytes(), self.backup.read_bytes()), (before, b"an older backup"))

    def test_a_crash_while_writing_the_backup_leaves_the_old_backup_whole(self):
        before = self.write()
        self.backup.write_bytes(b"an older backup")

        def crash(number):
            self.assertTrue((self.folder / "todo.json.bak.tmp").exists())  # it is the backup that is being written
            raise KeyboardInterrupt

        with mock.patch("os.fsync", crash), self.assertRaises(KeyboardInterrupt):
            todo.main(["done", "1"], self.file)
        self.assertEqual(self.backup.read_bytes(), b"an older backup")
        self.assertEqual(self.file.read_bytes(), before)

    def test_a_list_that_cannot_be_replaced_after_the_backup_is_kept(self):
        before = self.write()
        real_replace = os.replace

        def only_the_backup(source, target):
            if Path(target) == self.file:
                raise OSError("No space left on device")
            real_replace(source, target)

        with mock.patch("os.replace", only_the_backup), self.assertRaisesRegex(ValueError, f"^{MESSAGE}$"):
            todo.main(["done", "1"], self.file)
        self.assertEqual(self.file.read_bytes(), before)
        self.assertEqual(self.backup.read_bytes(), before)
        self.assertEqual(self.files(), ["todo.json", "todo.json.bak"])

    @unittest.skipIf(os.name == "nt", "Windows has no such permissions")
    def test_the_backup_of_a_private_list_is_private_too(self):
        self.write()
        self.file.chmod(0o600)
        todo.main(["done", "1"], self.file)
        self.assertEqual(stat.S_IMODE(self.backup.stat().st_mode), 0o600)

    def test_saving_the_list_makes_the_backup(self):
        before = self.write()
        todo.save([], self.file)
        self.assertEqual(self.backup.read_bytes(), before)

    def test_the_readme_has_the_new_paragraph(self):
        lines = (PROGRAM.parent / "README.md").read_text().splitlines()
        saved = next(i for i, line in enumerate(lines) if line.startswith("If the list can't be saved"))
        self.assertEqual(lines[saved + 1:saved + 3], ["", PARAGRAPH])

    def test_git_ignores_the_backup(self):
        self.assertIn("todo.json.bak", (PROGRAM.parent / ".gitignore").read_text().splitlines())


if __name__ == "__main__":
    unittest.main()
