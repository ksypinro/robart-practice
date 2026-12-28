"""Adding words to the end of a task with append. Run these with: python3 -m unittest"""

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
LINE = 'python3 todo.py append 1 "and bread"'
ABOVE = 'python3 todo.py edit 1 "Buy bread"'
PARAGRAPH = (
    "`append` adds words to the end of the text of a task, with a space between. "
    "The whole text follows the same rules as with `edit`."
)


def task(text, done=False, **more):
    return {"text": text, "done": done, **more}


class AppendTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "todo.json"
        self.fill(task("Buy milk"), task("Call Ada"))

    def fill(self, *tasks):
        self.file.write_text(json.dumps(tasks))

    def saved(self):
        return json.loads(self.file.read_text())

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

    def assert_run(self, words, stdout):
        result = self.run_program(*words)
        self.assertEqual((result.stdout, result.stderr, result.returncode), (stdout, "", 0))

    def assert_refused(self, words, message):
        """Run the program, and check that it explains the mistake and changes or creates no file."""
        for path in self.file.parent.iterdir():
            os.utime(path, (0, 0))  # long ago, so that writing a file again can't go unnoticed
        before = self.state()
        result = self.run_program(*words)
        self.assertEqual((result.stdout, result.stderr, result.returncode), ("", message, 1))
        self.assertEqual(self.state(), before)

    def test_the_words_are_saved_and_the_whole_list_is_printed(self):
        listed = "1. [ ] Buy milk and bread\n2. [ ] Call Ada\n"
        self.assert_run(["append", "1", "and bread"], listed)
        self.assertEqual(self.saved(), [task("Buy milk and bread"), task("Call Ada")])
        self.assert_run(["list"], listed)

    def test_spaces_around_are_removed_and_a_second_time_adds_again(self):
        for kept in ("Buy milk and  bread", "Buy milk and  bread and  bread"):
            self.assert_run(["append", "1", "  and  bread "], f"1. [ ] {kept}\n2. [ ] Call Ada\n")
            self.assertEqual(self.saved()[0], task(kept))

    def test_the_task_keeps_its_number_place_star_date_and_state(self):
        self.fill(task("Buy milk", done=True, important=True, due="2027-01-31"), task("Call Ada"))
        listed = "2. [ ] Call Ada\n1. [x] ! Buy milk and bread (due 2027-01-31)\n"
        self.assert_run(["append", "1", "and bread"], listed)
        self.assertEqual(
            self.saved(),
            [task("Buy milk and bread", done=True, important=True, due="2027-01-31"), task("Call Ada")],
        )

    def test_a_number_that_is_not_on_the_list_is_explained(self):
        for number in ("9", "3", "0"):
            with self.subTest(number=number):
                self.assert_refused(["append", number, "and bread"], f"There is no task {number}\n")
        self.file.unlink()
        self.assert_refused(["append", "1", "and bread"], "There is no task 1\n")
        self.assertEqual(self.state(), {})

    def test_empty_words_are_refused(self):
        for words in ("", "   "):
            with self.subTest(words=words):
                self.assert_refused(["append", "1", words], "A task needs some text\n")

    def test_200_characters_fit_and_201_do_not(self):
        room = 200 - len("Buy milk ")
        self.assert_refused(["append", "1", "a" * (room + 1)], "A task can have at most 200 characters\n")
        self.assert_run(["append", "1", f"  {'a' * room}  "], f"1. [ ] Buy milk {'a' * room}\n2. [ ] Call Ada\n")
        self.assertEqual(len(self.saved()[0]["text"]), 200)

    def test_the_text_of_another_open_task_is_refused(self):
        for done in (False, True):
            with self.subTest(done=done):
                self.fill(task("Buy milk", done=done), task("BUY MILK AND BREAD"))
                self.assert_refused(["append", "1", "and bread"], '"BUY MILK AND BREAD" is already on the list\n')

    def test_the_text_of_a_finished_task_is_allowed(self):
        self.fill(task("Buy milk"), task("Buy milk and bread", done=True))
        self.assert_run(["append", "1", "and bread"], "1. [ ] Buy milk and bread\n2. [x] Buy milk and bread\n")

    def test_anything_but_a_number_and_one_text_shows_the_help_text(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about append
        for words in ([], ["1"], ["x", "and bread"], ["-1", "and bread"], ["1.5", "and bread"], ["", "and bread"],
                      ["1", "and", "bread"]):
            with self.subTest(words=words):
                self.assert_refused(["append", *words], HELP)

    def test_the_first_mistake_in_the_order_is_printed(self):
        long = "a" * 201
        self.fill(task("a" * 200), task(f"{'a' * 200} b"))
        self.assert_refused(["append", "x", ""], HELP)  # help text before everything else
        self.assert_refused(["append", "9", " "], "There is no task 9\n")
        self.assert_refused(["append", "9", long], "There is no task 9\n")
        self.assert_refused(["append", "1", " " * 201], "A task needs some text\n")
        self.assert_refused(["append", "1", "b"], "A task can have at most 200 characters\n")  # also on the list

    def test_a_mistake_leaves_the_backup_alone(self):
        self.file.with_name("todo.json.bak").write_text("[]")
        self.assert_refused(["append", "9", "and bread"], "There is no task 9\n")
        self.assert_refused(["append", "1", ""], "A task needs some text\n")

    def test_the_help_text_has_the_new_line_below_edit(self):
        lines = todo.__doc__.strip().splitlines()
        self.assertEqual(lines[lines.index(ABOVE) + 1], LINE)

    def test_the_readme_has_the_new_line_below_edit(self):
        lines = README.read_text().split("```bash\n")[1].split("```")[0].splitlines()
        self.assertEqual(lines[lines.index(ABOVE) + 1], LINE)

    def test_the_readme_has_the_new_paragraph(self):
        paragraphs = README.read_text().split("\n\n")
        self.assertIn(PARAGRAPH, paragraphs)
        self.assertTrue(paragraphs[paragraphs.index(PARAGRAPH) - 1].startswith("With `add` and `edit`"))

    def test_what_the_ticket_leaves_out_is_not_there(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about append
        for words in (["all", "and bread"], ["1", "2", "and bread"], ["1", "and bread", "--star"],
                      ["1", "and bread", "--due", "2027-01-31"]):
            with self.subTest(words=words):
                self.assert_refused(["append", *words], HELP)

    def test_the_other_commands_behave_as_before(self):
        self.assert_run(["append", "1", "and bread"], "1. [ ] Buy milk and bread\n2. [ ] Call Ada\n")
        self.assert_refused(["edit", "1", " "], "A task needs some text\n")
        self.assert_refused(["add", "call ada"], '"Call Ada" is already on the list\n')
        self.assert_run(["edit", "1", "Mop"], "1. [ ] Mop\n2. [ ] Call Ada\n")
        self.assert_run(["add", "Cook"], "1. [ ] Mop\n2. [ ] Call Ada\n3. [ ] Cook\n")


if __name__ == "__main__":
    unittest.main()
