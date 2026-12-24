"""Adding the lines of a text file as tasks with import. Run these with: python3 -m unittest"""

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
LINE = "python3 todo.py import tasks.txt"
TASKS = [{"text": "Water plants", "done": True}, {"text": "Pay rent", "done": False}]


class ImportTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.file = self.folder / "todo.json"
        self.source = self.folder / "tasks.txt"

    def fill(self, tasks=TASKS):
        self.file.write_text(json.dumps(tasks))

    def write(self, *lines):
        self.source.write_bytes("".join(f"{line}\n" for line in lines).encode("utf-8"))

    def run_program(self, *words):
        """Run the real program in the folder of the list, as a person would."""
        return subprocess.run(
            [sys.executable, str(Path(todo.__file__).resolve()), *words],
            cwd=self.folder, capture_output=True, text=True, encoding="utf-8",
            env={**os.environ, "TODO_FILE": "", "PYTHONIOENCODING": "utf-8"},
        )

    def state(self):
        """Everything in the folder of the list, with its content and the time it was written."""
        return {
            str(p.relative_to(self.folder)): (p.read_bytes() if p.is_file() else None, p.lstat().st_mtime_ns)
            for p in self.folder.rglob("*")
        }

    def assert_run(self, words, stdout, stderr, code):
        """Run the program, and check what it prints and that it leaves everything as it is."""
        before = self.state()
        result = self.run_program(*words)
        self.assertEqual((result.stdout, result.stderr, result.returncode), (stdout, stderr, code))
        self.assertEqual(self.state(), before)

    def assert_import(self, stdout):
        result = self.run_program("import", "tasks.txt")
        self.assertEqual((result.stdout, result.stderr, result.returncode), (stdout, "", 0))

    def test_each_line_becomes_an_open_task(self):
        self.write("Buy milk", "", "Call Ada")
        self.assert_import("1. [ ] Buy milk\n2. [ ] Call Ada\n")
        self.assertEqual(todo.load(self.file),
                         [{"text": "Buy milk", "done": False}, {"text": "Call Ada", "done": False}])

    def test_new_tasks_go_after_the_old_ones_and_the_list_is_printed_once(self):
        self.fill()
        self.write("  Buy  milk \t", "   ", "\t", "", "Grüße Zoë ✓", "Call Ada")
        self.assert_import("2. [ ] Pay rent\n3. [ ] Buy  milk\n4. [ ] Grüße Zoë ✓\n5. [ ] Call Ada\n"
                           "1. [x] Water plants\n")
        self.assertEqual(todo.load(self.file), TASKS + [
            {"text": text, "done": False} for text in ("Buy  milk", "Grüße Zoë ✓", "Call Ada")])

    def test_only_line_breaks_end_a_line(self):
        for data in (b"Buy milk\r\nCall Ada\r\n", b"Buy milk\rCall Ada", b"\xef\xbb\xbfBuy milk\nCall Ada"):
            with self.subTest(data=data):
                self.file.unlink(missing_ok=True)
                self.source.write_bytes(data)
                self.assert_import("1. [ ] Buy milk\n2. [ ] Call Ada\n")
        self.file.unlink()
        self.write("Buy\fmilk today")
        self.run_program("import", "tasks.txt")
        self.assertEqual(todo.load(self.file), [{"text": "Buy\fmilk today", "done": False}])

    def test_a_file_with_no_line_to_add_changes_nothing(self):
        listed = "2. [ ] Pay rent\n1. [x] Water plants\n"
        for content, printed in ((None, "Nothing to do\n"), ("[]", "Nothing to do\n"), (json.dumps(TASKS), listed)):
            for data in (b"", b"\n\n", b"   \n \t \n  ", b"\xef\xbb\xbf\n"):
                with self.subTest(content=content, data=data):
                    self.file.unlink(missing_ok=True)
                    if content is not None:
                        self.file.write_text(content)
                    self.source.write_bytes(data)
                    self.assert_run(["import", "tasks.txt"], printed, "", 0)

    def test_a_line_that_add_would_refuse_gets_the_message_of_add(self):
        self.fill()
        long = "A task can have at most 200 characters"
        cases = (
            (["x" * 201], long),
            (["pay RENT"], '"Pay rent" is already on the list'),
            (["Buy milk", "  BUY MILK "], '"Buy milk" is already on the list'),
        )
        for lines, message in cases:
            with self.subTest(lines=lines):
                self.write(*lines)
                self.assert_run(["import", "tasks.txt"], "", message + "\n", 1)

    def test_the_longest_text_and_the_text_of_a_finished_task_are_added(self):
        self.fill()
        self.write(f"  {'é' * 200}  ", "water PLANTS")
        self.run_program("import", "tasks.txt")
        self.assertEqual(todo.load(self.file), TASKS + [
            {"text": "é" * 200, "done": False}, {"text": "water PLANTS", "done": False}])

    def test_only_the_first_refused_line_is_named_and_nothing_is_added(self):
        cases = (
            (["Buy milk", "x" * 201, "Pay rent", "Call Ada"], "A task can have at most 200 characters"),
            (["Buy milk", "Pay rent", "x" * 201], '"Pay rent" is already on the list'),
        )
        for content in (None, json.dumps(TASKS)):
            if content is not None:
                self.file.write_text(content)
            for lines, message in cases:
                with self.subTest(content=content, message=message):
                    if content is None and message.startswith('"'):
                        lines = ["Pay rent", *lines]  # with no list, only an earlier line can make it a duplicate
                    self.write(*lines)
                    self.assert_run(["import", "tasks.txt"], "", message + "\n", 1)

    def test_a_file_that_cannot_be_read_is_named_as_typed(self):
        (self.folder / "notes").mkdir()
        (self.folder / "latin.txt").write_bytes(b"Buy milk\nGr\xfc\xdfe\n")
        (self.folder / "cut.txt").write_bytes(b"\xef\xbb")
        self.write("Buy milk")
        names = ("missing.txt", "./missing.txt", "notes", "notes/", "tasks.txt/", "latin.txt", "cut.txt")
        for content in (None, json.dumps(TASKS)):
            if content is not None:
                self.file.write_text(content)
            for name in names:
                with self.subTest(content=content, name=name):
                    self.assert_run(["import", name], "", f"{name} can't be read\n", 1)

    @unittest.skipIf(not hasattr(os, "geteuid") or os.geteuid() == 0, "this user can open every file")
    def test_a_file_that_may_not_be_opened_cannot_be_read(self):
        self.fill()
        self.write("Buy milk")
        self.source.chmod(0)
        result = self.run_program("import", "tasks.txt")
        self.assertEqual((result.stdout, result.stderr, result.returncode), ("", "tasks.txt can't be read\n", 1))
        self.assertEqual(todo.load(self.file), TASKS)

    def test_a_wrong_number_of_words_or_an_empty_path_is_a_mistake(self):
        self.fill()
        self.write("Buy milk")
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about import
        for words in ([], [""], ["tasks.txt", "tasks.txt"], ["tasks.txt", ""]):
            with self.subTest(words=words):
                self.assert_run(["import", *words], "", HELP, 1)

    def test_the_help_text_and_the_readme_have_the_import_line(self):
        self.assertIn(LINE, todo.__doc__.splitlines())
        first_block = README.read_text().split("```bash\n")[1].split("```")[0]
        self.assertIn(LINE, first_block.splitlines())

    def test_a_markdown_checklist_is_taken_as_plain_text(self):
        self.write("- [ ] Buy milk", "- [x] ! Call Ada (due 2027-01-31)")
        self.run_program("import", "tasks.txt")
        self.assertEqual(todo.load(self.file), [
            {"text": "- [ ] Buy milk", "done": False},
            {"text": "- [x] ! Call Ada (due 2027-01-31)", "done": False}])


if __name__ == "__main__":
    unittest.main()
