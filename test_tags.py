"""Showing the tags of the open tasks with tags. Run these with: python3 -m unittest"""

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
LINE = "python3 todo.py tags"
SENTENCE = (
    "A word that starts with `#`, such as `#home`, is a tag. "
    "`tags` shows each tag of the open tasks with the number of open tasks that have it."
)


def task(text, done=False):
    return {"text": text, "done": done}


class TagsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "todo.json"

    def fill(self, *tasks):
        self.file.write_text(json.dumps(tasks))  # not laid out as the program saves it

    def run_todo(self, *words):
        return todo.main(list(words), self.file)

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

    def assert_run(self, words, stdout, stderr="", code=0):
        """Run the program, and check what it prints and that it changes and creates no file."""
        if self.file.exists():
            os.utime(self.file, (0, 0))  # long ago, so that writing the file again can't go unnoticed
        before = self.state()
        result = self.run_program(*words)
        self.assertEqual((result.stdout, result.stderr, result.returncode), (stdout, stderr, code))
        self.assertEqual(self.state(), before)

    def test_the_example_of_the_ticket(self):
        self.fill(
            task("Call Ada #work"),
            task("Mop the floor #Home"),
            task("Buy soap #home #home"),
            task("Water plants #garden", done=True),
        )
        self.assert_run(["tags"], "#home 2\n#work 1\n")

    def test_a_tag_is_a_word_that_starts_with_a_hash_and_has_more(self):
        self.fill(task("# a#b c# #x ##"), task("#end. #end, #end"))
        self.assertEqual(self.run_todo("tags"), "## 1\n#end 1\n#end, 1\n#end. 1\n#x 1")

    def test_spaces_and_line_breaks_separate_words(self):
        self.fill(task("#one  #two\n#three\r\n#four\r#five"))
        self.assertEqual(self.run_todo("tags"), "#five 1\n#four 1\n#one 1\n#three 1\n#two 1")

    def test_each_open_task_counts_once_and_finished_ones_not_at_all(self):
        self.fill(
            task("#a #a #a"),
            task("#a #b"),
            task("#a #b #old", done=True),
        )
        self.assertEqual(self.run_todo("tags"), "#a 2\n#b 1")

    def test_capital_letters_make_no_difference(self):
        self.fill(task("#Home #HOME"), task("#home"), task("#ÄRGER"), task("#ärger"))
        self.assertEqual(self.run_todo("tags"), "#home 2\n#ärger 2")

    def test_the_lines_are_sorted_by_tag_not_by_number(self):
        self.fill(task("#zoo #Mid"), task("#zoo"), task("#zoo #apple"))
        self.assertEqual(self.run_todo("tags"), "#apple 1\n#mid 1\n#zoo 3")

    def test_without_a_tag_nothing_is_found(self):
        contents = (None, "[]", json.dumps([task("Mop # a#b"), task("Water plants #garden", done=True)]))
        for content in contents:
            with self.subTest(content=content):
                if content is not None:
                    self.file.write_text(content)
                self.assert_run(["tags"], "Nothing found\n")

    def test_a_word_after_tags_is_a_mistake(self):
        self.assertIn(LINE, HELP.splitlines())  # the help text that knows about tags
        for content in (None, json.dumps([task("Mop #home")])):
            if content is not None:
                self.file.write_text(content)
            for words in (["home"], ["#home"], ["tags"], [""], ["x", "y"]):
                with self.subTest(content=content, words=words):
                    self.assert_run(["tags", *words], "", HELP, 1)

    def test_the_list_file_is_not_changed_or_created(self):
        self.assert_run(["tags"], "Nothing found\n")
        self.assertFalse(self.file.exists())
        self.fill(task("Mop #Home"))
        self.assert_run(["tags"], "#home 1\n")

    def test_the_help_text_has_the_new_line(self):
        self.assertIn(LINE, todo.__doc__.strip().splitlines())

    def test_the_readme_has_the_new_line(self):
        first_block = README.read_text().split("```bash\n")[1].split("```")[0]
        self.assertIn(LINE, first_block.splitlines())

    def test_the_readme_explains_tags_between_the_first_block_and_todo_file(self):
        after_block = README.read_text().split("```bash\n", 1)[1].split("```", 1)[1]
        self.assertIn(SENTENCE, after_block.split("TODO_FILE")[0].splitlines())

    def test_tasks_with_tags_are_saved_and_printed_as_before(self):
        self.run_todo("add", "Mop #Home #home.")
        self.assertEqual(self.run_todo("list"), "1. [ ] Mop #Home #home.")
        self.assertEqual(json.loads(self.file.read_text()), [task("Mop #Home #home.")])
        self.assertEqual(self.run_todo("tags"), "#home 1\n#home. 1")


if __name__ == "__main__":
    unittest.main()
