"""Adding a task as important from the start with add --star. Run these with: python3 -m unittest"""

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
LINE = 'python3 todo.py add "Buy milk" --star'


class AddStarTest(unittest.TestCase):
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

    def saved(self):
        return json.loads(self.file.read_text())

    def state(self):
        """Every file in the folder of the list, with its content and the time it was written."""
        return {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.file.parent.iterdir()}

    def assert_run(self, words, stdout, stderr, code):
        result = self.run_program(*words)
        self.assertEqual((result.stdout, result.stderr, result.returncode), (stdout, stderr, code))

    def assert_refused(self, words, message):
        """Run the program, and check that it explains the mistake and changes or creates no file."""
        before = self.state()
        self.assert_run(words, "", message, 1)
        self.assertEqual(self.state(), before)

    def test_the_first_task_is_added_with_a_mark(self):
        self.assert_run(["add", "Buy milk", "--star"], "1. [ ] ! Buy milk\n", "", 0)

    def test_the_new_task_goes_to_the_end_and_the_list_is_printed_once(self):
        self.run_todo("add", "Call Ada")
        self.run_todo("add", "Water plants")
        self.run_todo("done", "1")
        listed = "2. [ ] Water plants\n3. [ ] ! Buy milk\n1. [x] Call Ada\n"
        self.assert_run(["add", "Buy milk", "--star"], listed, "", 0)
        self.assert_run(["list"], listed, "", 0)
        self.assertEqual([task["text"] for task in self.saved()], ["Call Ada", "Water plants", "Buy milk"])

    def test_it_is_saved_as_after_add_and_star_and_star_takes_the_mark_away(self):
        self.run_todo("add", "Buy milk")
        self.run_todo("star", "1")
        later = self.file.read_text()
        self.file.unlink()
        self.run_todo("add", "Buy milk", "--star")
        self.assertEqual(self.file.read_text(), later)
        self.assertEqual(self.saved(), [{"text": "Buy milk", "done": False, "important": True}])
        self.assertEqual(self.run_todo("star", "1"), "1. [ ] Buy milk")
        self.assertEqual(self.saved(), [{"text": "Buy milk", "done": False}])

    def test_spaces_around_the_text_are_removed_and_200_characters_fit(self):
        for text, kept in (("  Buy milk  ", "Buy milk"), (f"  {'a' * 200}  ", "a" * 200)):
            with self.subTest(text=text):
                self.file.unlink(missing_ok=True)
                self.assertEqual(self.run_todo("add", text, "--star"), f"1. [ ] ! {kept}")
                self.assertEqual(self.saved(), [{"text": kept, "done": False, "important": True}])

    def test_a_refused_text_is_explained_and_no_file_is_changed_or_created(self):
        cases = [("", "A task needs some text\n"), ("   ", "A task needs some text\n"),
                 ("a" * 201, "A task can have at most 200 characters\n")]
        for text, message in cases:
            with self.subTest(text=text, list="none"):
                self.assert_refused(["add", text, "--star"], message)
                self.assertEqual(self.state(), {})
        self.run_todo("add", "Buy milk")
        for text, message in [*cases, ("  Buy milk ", '"Buy milk" is already on the list\n')]:
            with self.subTest(text=text, list="one task"):
                self.assert_refused(["add", text, "--star"], message)

    def test_an_open_task_with_the_same_text_is_refused_and_gets_no_mark(self):
        self.run_todo("add", "Buy milk")
        self.assert_refused(["add", "BUY MILK", "--star"], '"Buy milk" is already on the list\n')
        self.assertEqual(self.saved(), [{"text": "Buy milk", "done": False}])

    def test_the_text_of_a_finished_task_can_be_added_again(self):
        self.run_todo("add", "Buy milk")
        self.run_todo("done", "1")
        self.assertEqual(self.run_todo("add", "Buy milk", "--star"), "2. [ ] ! Buy milk\n1. [x] Buy milk")

    def test_only_the_exact_word_in_its_place_counts(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about --star
        cases = (
            ["add", "Buy milk", "--STAR"],
            ["add", "Buy milk", "--star", "x"],
            ["add", "Buy milk", "--star", "--star"],
            ["add", "--star", "Buy milk"],
            ["add", "Buy milk", "--important"],
        )
        for content in (None, '[{"text": "Call Ada", "done": false}]'):
            if content is not None:
                self.file.write_text(content)
            for words in cases:
                with self.subTest(words=words, content=content):
                    self.assert_refused(words, HELP)

    def test_star_and_due_cant_be_combined(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about --star
        cases = (
            ["add", "Buy milk", "--due", "2027-01-31", "--star"],
            ["add", "Buy milk", "--star", "--due", "2027-01-31"],
        )
        for content in (None, '[{"text": "Call Ada", "done": false}]'):
            if content is not None:
                self.file.write_text(content)
            for words in cases:
                with self.subTest(words=words, content=content):
                    self.assert_refused(words, HELP)

    def test_add_without_star_prints_and_saves_no_mark(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about --star
        self.assert_run(["add", "Buy milk"], "1. [ ] Buy milk\n", "", 0)
        self.assert_run(["add", "Call Ada", "--due", "2027-01-31"],
                        "1. [ ] Buy milk\n2. [ ] Call Ada (due 2027-01-31)\n", "", 0)
        self.assertEqual(self.saved(), [{"text": "Buy milk", "done": False},
                                        {"text": "Call Ada", "done": False, "due": "2027-01-31"}])

    def test_no_short_form_and_no_star_with_other_commands(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about --star
        self.run_todo("add", "Buy milk")
        self.run_todo("done", "1")
        (self.file.parent / "tasks.txt").write_text("Call Ada\n")
        for words in (
            ["add", "Call Ada", "-s"],
            ["edit", "1", "Buy bread", "--star"],
            ["copy", "1", "--star"],
            ["import", "tasks.txt", "--star"],
        ):
            with self.subTest(words=words):
                self.assert_refused(words, HELP)

    def test_the_help_text_has_the_new_line(self):
        self.assertIn(LINE, todo.__doc__.splitlines())

    def test_the_readme_has_the_new_line(self):
        first_block = README.read_text().split("```bash\n")[1].split("```")[0]
        self.assertIn(LINE, first_block.splitlines())


if __name__ == "__main__":
    unittest.main()
