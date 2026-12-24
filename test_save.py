"""Saving the list safely. Run these with: python3 -m unittest"""

import errno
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
README = PROGRAM.parent / "README.md"
MESSAGE = "The list can't be saved"
LINE = (
    'If the list can\'t be saved, you see "The list can\'t be saved", and the old list stays as it was. '
    "A crash while saving never leaves half a file."
)
# one call of each command that saves
SAVING = (
    ["add", "Water plants"], ["edit", "1", "Buy bread"], ["done", "1"], ["done", "all"], ["undo", "2"],
    ["remove", "1"], ["star", "1"], ["move", "2", "1"],
)
FULL = OSError(errno.ENOSPC, "No space left on device")
ROOT = hasattr(os, "geteuid") and os.geteuid() == 0  # root may write to a write-protected file


class SaveTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name).resolve()
        self.file = self.folder / "todo.json"
        self.temp = self.folder / "todo.json.tmp"

    def run_program(self, *words, value=""):
        """Run the real program in the folder of the list, as a person would."""
        return subprocess.run(
            [sys.executable, str(PROGRAM), *words], cwd=self.folder, capture_output=True, text=True,
            env={**os.environ, "TODO_FILE": value},
        )

    def assert_run(self, words, stdout, stderr="", code=0, value=""):
        result = self.run_program(*words, value=value)
        self.assertEqual((result.stdout, result.stderr, result.returncode), (stdout, stderr, code))

    def write(self, file=None):
        """Write a list in a way that the program would not, so that writing it again can't go unnoticed."""
        content = b'[{"text": "Buy milk", "done": false}, {"text": "Call Ada", "done": true}]'
        (file or self.file).write_bytes(content)
        return content

    def files(self):
        return sorted(path.relative_to(self.folder).as_posix() for path in self.folder.rglob("*"))

    def protect(self, path, mode):
        old = stat.S_IMODE(path.stat().st_mode)
        path.chmod(mode)
        self.addCleanup(path.chmod, old)

    def test_every_command_that_saves_writes_a_temporary_file_and_replaces_the_list(self):
        real_open, real_os_open, real_fsync, real_replace = Path.open, os.open, os.fsync, os.replace
        for words in SAVING:
            with self.subTest(words=words):
                before = self.write()
                backup, backup_temp = self.folder / "todo.json.bak", self.folder / "todo.json.bak.tmp"
                steps, written = [], []

                def spy_open(path, mode="r", *args, **kwargs):
                    if set(mode) & set("wax+"):
                        written.append(path)
                    return real_open(path, mode, *args, **kwargs)

                def spy_fsync(number):
                    temp = backup_temp if backup_temp.exists() else self.temp
                    steps.append(("fsync", temp.read_text()))  # all of it has to be flushed by now
                    real_fsync(number)

                def spy_replace(source, target):
                    steps.append(("replace", Path(source), Path(target), self.file.read_bytes()))
                    real_replace(source, target)

                with mock.patch.object(Path, "open", spy_open), mock.patch("os.fsync", spy_fsync), \
                        mock.patch("os.replace", spy_replace), mock.patch("os.open", wraps=real_os_open) as os_open:
                    todo.main(words, self.file)
                self.assertEqual(written, [backup_temp, self.temp])
                self.assertNotIn(self.file, [Path(call.args[0]) for call in os_open.call_args_list])
                saved = self.file.read_text()
                self.assertEqual(steps, [
                    ("fsync", before.decode()), ("replace", backup_temp, backup, before),
                    ("fsync", saved), ("replace", self.temp, self.file, before),
                ])
                self.assertEqual(backup.read_bytes(), before)
                self.assertEqual(saved, json.dumps(json.loads(saved), indent=2))

    def test_the_temporary_file_is_next_to_the_list_and_gone_afterwards(self):
        (self.folder / "lists").mkdir()
        for value, name in (("", "todo.json"), ("lists/work.json", "lists/work.json")):
            with self.subTest(value=value):
                with mock.patch("os.replace", wraps=os.replace) as replace:
                    todo.main(["add", "Buy milk"], self.folder / name)
                self.assertEqual(replace.call_args.args, (self.folder / f"{name}.tmp", self.folder / name))
                self.assert_run(["add", "Call Ada"], "1. [ ] Buy milk\n2. [ ] Call Ada\n", value=value)
                self.assertFalse((self.folder / f"{name}.tmp").exists())
        self.assertEqual(self.files(), ["lists", "lists/work.json", "lists/work.json.bak", "todo.json", "todo.json.bak"])

    def test_a_leftover_temporary_file_is_ignored_and_overwritten(self):
        for leftover in (b'[{"text": "Old", "done": false}]', b'[{"text": "Buy milk", "do', b""):
            with self.subTest(leftover=leftover):
                self.write()
                self.temp.write_bytes(leftover)
                self.assert_run(["list"], "1. [ ] Buy milk\n2. [x] Call Ada\n")
                self.assertEqual(self.temp.read_bytes(), leftover)
                self.assert_run(["done", "1"], "1. [x] Buy milk\n2. [x] Call Ada\n")
                self.assertEqual(self.files(), ["todo.json", "todo.json.bak"])

    def test_a_leftover_that_links_to_the_list_does_not_get_the_list_opened(self):
        self.write()
        os.link(self.file, self.temp)
        with mock.patch("os.replace", side_effect=FULL):
            before = self.file.read_bytes()
            with self.assertRaisesRegex(ValueError, MESSAGE):
                todo.main(["done", "1"], self.file)
        self.assertEqual(self.file.read_bytes(), before)
        self.assertEqual(self.files(), ["todo.json"])

    def test_a_failure_is_explained_and_changes_nothing(self):
        for name in ("os.replace", "os.fsync", "pathlib.Path.open"):
            for words in SAVING:
                with self.subTest(name=name, words=words):
                    before = self.write()
                    real_open = Path.open

                    def full(path, mode="r", *args, **kwargs):
                        if "x" in mode:
                            raise FULL
                        return real_open(path, mode, *args, **kwargs)

                    patch = mock.patch(name, full) if name.endswith("open") else mock.patch(name, side_effect=FULL)
                    with patch, self.assertRaisesRegex(ValueError, f"^{MESSAGE}$"):
                        todo.main(words, self.file)
                    self.assertEqual(self.file.read_bytes(), before)
                    self.assertEqual(self.files(), ["todo.json"])

    @unittest.skipIf(ROOT, "root may write everywhere")
    def test_a_write_protected_list_or_folder_is_explained_and_kept(self):
        for path, mode in ((self.file, 0o444), (self.folder, 0o555)):
            with self.subTest(path=path):
                before = self.write()
                self.protect(path, mode)
                for words in SAVING:
                    self.assert_run(words, "", MESSAGE + "\n", 1)
                self.assertEqual(self.file.read_bytes(), before)
                self.assertEqual(self.files(), ["todo.json"])
                path.chmod(0o755 if path == self.folder else 0o644)

    def test_a_folder_in_the_place_of_the_temporary_file_is_explained(self):
        before = self.write()
        self.temp.mkdir()
        self.assert_run(["done", "1"], "", MESSAGE + "\n", 1)
        self.assertEqual(self.file.read_bytes(), before)

    def test_other_mistakes_keep_their_messages(self):
        self.assert_run(["add", "Buy milk"], "", "There is no folder no/such\n", 1, value="no/such/work.json")
        before = self.write()
        with mock.patch("os.replace", side_effect=FULL):
            for words, message in (
                (["done", "9"], "There is no task 9"),
                (["add", " "], "A task needs some text"),
                (["add", "Buy milk"], '"Buy milk" is already on the list'),
                (["dance"], todo.__doc__.strip()),
            ):
                with self.subTest(words=words):
                    with self.assertRaises(ValueError) as caught:
                        todo.main(words, self.file)
                    self.assertEqual(str(caught.exception), message)
        self.assertEqual(self.file.read_bytes(), before)

    @unittest.skipIf(os.name == "nt", "Windows has no such permissions")
    def test_the_permissions_stay_and_a_new_list_gets_the_usual_ones(self):
        old = os.umask(0o027)
        self.addCleanup(os.umask, old)
        todo.main(["add", "Buy milk"], self.file)
        self.assertEqual(stat.S_IMODE(self.file.stat().st_mode), 0o640)
        for mode in (0o600, 0o664, 0o755):
            with self.subTest(mode=oct(mode)):
                self.file.chmod(mode)
                todo.main(["star", "1"], self.file)
                self.assertEqual(stat.S_IMODE(self.file.stat().st_mode), mode)

    def test_a_symbolic_link_stays_and_its_file_is_replaced(self):
        (self.folder / "lists").mkdir()
        real = self.folder / "lists" / "work.json"
        for exists in (True, False):
            with self.subTest(exists=exists):
                if exists:
                    self.write(real)
                else:
                    real.unlink()
                    self.file.unlink()
                self.file.symlink_to(Path("lists") / "work.json")
                with mock.patch("os.replace", wraps=os.replace) as replace:
                    todo.main(["add", "Water plants"], self.file)
                self.assertEqual(replace.call_args.args, (self.folder / "lists" / "work.json.tmp", real))
                self.assertTrue(self.file.is_symlink())
                self.assertEqual(json.loads(real.read_text())[-1]["text"], "Water plants")
                self.assertEqual(self.files(), ["lists", "lists/work.json", "todo.json", "todo.json.bak"])

    def test_a_link_that_leads_nowhere_but_to_itself_is_kept(self):
        self.file.symlink_to("todo.json")
        self.assert_run(["add", "Buy milk"], "", MESSAGE + "\n", 1)
        self.assertTrue(self.file.is_symlink())
        self.assertEqual(self.files(), ["todo.json"])

    def test_the_readme_has_the_new_line(self):
        text = README.read_text()
        example = text.index('TODO_FILE=work.json python3 todo.py add "Buy milk"')
        tests = text.index("Run the tests before you commit:")
        self.assertIn(LINE, text[example:tests].splitlines())


if __name__ == "__main__":
    unittest.main()
