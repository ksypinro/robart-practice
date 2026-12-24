"""What happens when todo.json is damaged. Run these with: python3 -m unittest"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROGRAM = Path(__file__).resolve().parent / "todo.py"
MESSAGE = "todo.json is damaged. Move it away to start a new list\n"
COMMANDS = (["list"], ["add", "Buy milk"], ["done", "1"], ["dance"], [])


class DamagedTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "todo.json"

    def run_todo(self, *words):
        """Run the real program in the folder of the list, as a person would."""
        return subprocess.run(
            [sys.executable, str(PROGRAM), *words], cwd=self.file.parent, capture_output=True, text=True
        )

    def check_damaged(self, content):
        for words in COMMANDS:
            with self.subTest(content=content, words=words):
                self.file.write_bytes(content)
                result = self.run_todo(*words)
                self.assertEqual((result.stdout, result.stderr), ("", MESSAGE))
                self.assertEqual(result.returncode, 1)
                self.assertEqual(self.file.read_bytes(), content)

    def test_a_damaged_file_is_explained_and_kept(self):
        for content in (b"not json", b'[{"text": "Buy milk", "do', b"\xff\xfe\x00"):
            self.check_damaged(content)

    def test_an_empty_file_is_damaged(self):
        self.check_damaged(b"")

    def test_without_a_file_everything_works(self):
        result = self.run_todo("list")
        self.assertEqual((result.stdout, result.returncode), ("Nothing to do\n", 0))
        self.assertFalse(self.file.exists())
        result = self.run_todo("add", "Buy milk")
        self.assertEqual((result.stdout, result.returncode), ("1. [ ] Buy milk\n", 0))
        result = self.run_todo("done", "1")
        self.assertEqual((result.stdout, result.returncode), ("1. [x] Buy milk\n", 0))


if __name__ == "__main__":
    unittest.main()
