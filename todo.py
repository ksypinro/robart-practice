"""A small to-do list for the terminal.

python3 todo.py add "Buy milk"
python3 todo.py list
python3 todo.py done 1
"""

import json
import sys
from pathlib import Path

FILE = Path("todo.json")


def load(file):
    if not file.exists():
        return []
    try:
        return json.loads(file.read_text())
    except ValueError:  # not JSON, or not even text
        raise ValueError("todo.json is damaged. Move it away to start a new list") from None


def add(tasks, text):
    if not text.strip():
        raise ValueError("A task needs some text")
    return [*tasks, {"text": text.strip(), "done": False}]


def finish(tasks, number):
    """Mark a task as done. The first one has number 1."""
    if not 1 <= number <= len(tasks):
        raise ValueError(f"There is no task {number}")
    return [{**task, "done": True} if i == number else task for i, task in enumerate(tasks, 1)]


def show(tasks):
    lines = [f"{i}. [{'x' if t['done'] else ' '}] {t['text']}" for i, t in enumerate(tasks, 1)]
    return "\n".join(lines) or "Nothing to do"


def main(words, file=FILE):
    """Carry out one command, and return what to print."""
    tasks = load(file)
    if words == ["list"]:
        return show(tasks)
    if len(words) == 2 and words[0] == "add":
        tasks = add(tasks, words[1])
    elif len(words) == 2 and words[0] == "done" and words[1].isdigit():
        tasks = finish(tasks, int(words[1]))
    else:
        raise ValueError(__doc__.strip())
    file.write_text(json.dumps(tasks, indent=2))
    return show(tasks)


if __name__ == "__main__":
    try:
        print(main(sys.argv[1:]))
    except ValueError as error:
        sys.exit(str(error))
