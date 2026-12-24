"""Writing the list into a Markdown file with export. Run these with: python3 -m unittest"""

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
LINE = "python3 todo.py export tasks.md"
TASKS = [
    {"text": "Call Ada", "done": True},
    {"text": "Buy milk", "done": False, "important": True, "due": "2027-01-31"},
    {"text": "Grüße *Zoë* ✓", "done": False},
]
CHECKLIST = "- [ ] ! Buy milk (due 2027-01-31)\n- [ ] Grüße *Zoë* ✓\n- [x] Call Ada\n"


class ExportTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.file = self.folder / "todo.json"

    def fill(self, tasks=TASKS):
        self.file.write_text(json.dumps(tasks))

    def run_program(self, *words, todo_file=""):
        """Run the real program in the folder of the list, as a person would."""
        return subprocess.run(
            [sys.executable, str(Path(todo.__file__).resolve()), *words],
            cwd=self.folder, capture_output=True, text=True, encoding="utf-8",
            env={**os.environ, "TODO_FILE": todo_file, "PYTHONIOENCODING": "utf-8"},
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

    def test_the_file_has_every_task_in_the_order_of_list(self):
        self.fill()
        listed = self.run_program("list").stdout.splitlines()
        self.run_program("export", "tasks.md")
        data = (self.folder / "tasks.md").read_bytes()
        self.assertEqual(data.decode("utf-8"), CHECKLIST)
        self.assertEqual(CHECKLIST.splitlines(), ["- " + line.split(". ", 1)[1] for line in listed])

    def test_a_text_of_two_lines_is_written_as_list_shows_it(self):
        self.fill([{"text": "Buy\n2. milk", "done": False}])
        self.run_program("export", "tasks.md")
        self.assertEqual((self.folder / "tasks.md").read_text(), "- [ ] Buy\n2. milk\n")

    def test_it_says_where_it_wrote_and_leaves_the_list(self):
        self.fill()
        for name in ("tasks.md", "./other.md"):
            with self.subTest(name=name):
                before = self.state()["todo.json"]
                result = self.run_program("export", name)
                self.assertEqual(
                    (result.stdout, result.stderr, result.returncode), (f"Exported to {name}\n", "", 0))
                self.assertEqual(self.state()["todo.json"], before)

    def test_the_list_of_todo_file_is_exported_and_left(self):
        other = self.folder / "work.json"
        other.write_text(json.dumps(TASKS))
        before = self.state()["work.json"]
        result = self.run_program("export", "tasks.md", todo_file="work.json")
        self.assertEqual(result.stdout, "Exported to tasks.md\n")
        self.assertEqual((self.folder / "tasks.md").read_text(encoding="utf-8"), CHECKLIST)
        self.assertEqual(self.state()["work.json"], before)
        self.assertFalse(self.file.exists())

    def test_what_exists_is_left_as_it_was(self):
        self.fill()
        (self.folder / "tasks.md").write_text("mine")
        (self.folder / "notes").mkdir()
        for name in ("tasks.md", "./tasks.md", "todo.json", "notes", "notes/", "."):
            with self.subTest(name=name):
                self.assert_run(["export", name], "", f"{name} already exists\n", 1)

    def test_a_link_to_nothing_exists_too(self):
        self.fill()
        (self.folder / "tasks.md").symlink_to("elsewhere.md")
        self.assert_run(["export", "tasks.md"], "", "tasks.md already exists\n", 1)

    def test_a_missing_folder_is_named(self):
        self.fill()
        (self.folder / "plain").write_text("a file, not a folder")
        for name, folder in (("notes/tasks.md", "notes"), ("a/b/tasks.md", "a/b"), ("plain/tasks.md", "plain")):
            with self.subTest(name=name):
                self.assert_run(["export", name], "", f"There is no folder {folder}\n", 1)

    def test_nothing_to_do_creates_no_file(self):
        for content in (None, "[]"):
            for exists in (False, True):
                with self.subTest(content=content, exists=exists):
                    if content is not None:
                        self.file.write_text(content)
                    if exists:
                        (self.folder / "tasks.md").write_text("mine")
                    self.assert_run(["export", "tasks.md"], "Nothing to do\n", "", 0)
                    self.file.unlink(missing_ok=True)
                    (self.folder / "tasks.md").unlink(missing_ok=True)

    def test_a_wrong_number_of_words_or_an_empty_name_is_a_mistake(self):
        self.fill()
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about export
        for words in ([], [""], ["tasks.md", "more.md"], ["tasks.md", ""]):
            with self.subTest(words=words):
                self.assert_run(["export", *words], "", HELP, 1)

    def test_the_help_text_and_the_readme_have_the_new_line(self):
        self.assertIn(LINE, todo.__doc__.splitlines())
        first_block = README.read_text().split("```bash\n")[1].split("```")[0]
        self.assertIn(LINE, first_block.splitlines())
        for text in (todo.__doc__.strip(), first_block.strip()):
            self.assertEqual(text.splitlines()[-1], "python3 todo.py help")


if __name__ == "__main__":
    unittest.main()
