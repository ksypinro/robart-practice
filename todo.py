"""A small to-do list for the terminal.

python3 todo.py add "Buy milk"
python3 todo.py list
python3 todo.py count
python3 todo.py find milk
python3 todo.py done 1
python3 todo.py done 1 3
python3 todo.py undo 1
python3 todo.py remove 1
python3 todo.py clear
"""

import json
import os
import sys
from pathlib import Path

FILE = Path(os.environ.get("TODO_FILE") or "todo.json")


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
    text = text.strip()
    for task in tasks:
        if not task["done"] and task["text"].casefold() == text.casefold():
            raise ValueError(f'"{task["text"]}" is already on the list')
    return [*tasks, {"text": text, "done": False}]


def finish(tasks, number):
    """Mark a task as done. The first one has number 1."""
    if not 1 <= number <= len(tasks):
        raise ValueError(f"There is no task {number}")
    return [{**task, "done": True} if i == number else task for i, task in enumerate(tasks, 1)]


def reopen(tasks, number):
    """Mark a task as open again. The first one has number 1."""
    if not 1 <= number <= len(tasks):
        raise ValueError(f"There is no task {number}")
    return [{**task, "done": False} if i == number else task for i, task in enumerate(tasks, 1)]


def remove(tasks, number):
    """Delete a task for good. The first one has number 1."""
    if not 1 <= number <= len(tasks):
        raise ValueError(f"There is no task {number}")
    return [task for i, task in enumerate(tasks, 1) if i != number]


def clear(tasks):
    """Delete every finished task for good."""
    return [task for task in tasks if not task["done"]]


def show(tasks, text="", nothing="Nothing to do"):
    """List the open tasks first, then the finished ones. Each task keeps the number of its place in the file.

    Only the tasks that contain text are listed, in capitals or not.
    """
    ordered = sorted(enumerate(tasks, 1), key=lambda item: item[1]["done"])
    found = [(i, t) for i, t in ordered if text.casefold() in t["text"].casefold()]
    lines = [f"{i}. [{'x' if t['done'] else ' '}] {t['text']}" for i, t in found]
    return "\n".join(lines) or nothing


def find(tasks, text):
    """List the tasks that contain text."""
    if not text.strip():
        raise ValueError("Search for some text")
    return show(tasks, text, "Nothing found")


def count(tasks):
    """Say in one line how many tasks are open and how many are done."""
    done = sum(task["done"] for task in tasks)
    return f"{len(tasks) - done} open, {done} done"


def main(words, file=FILE):
    """Carry out one command, and return what to print."""
    tasks = load(file)
    if words == ["list"]:
        return show(tasks)
    if words == ["count"]:
        return count(tasks)
    if len(words) == 2 and words[0] == "find":
        return find(tasks, words[1])
    if len(words) == 2 and words[0] == "add":
        tasks = add(tasks, words[1])
    elif len(words) >= 2 and words[0] == "done" and all(word.isdigit() for word in words[1:]):
        for word in words[1:]:
            tasks = finish(tasks, int(word))  # a wrong number stops here, before anything is saved
    elif len(words) == 2 and words[0] == "undo" and words[1].isdecimal():
        tasks = reopen(tasks, int(words[1]))
    elif len(words) == 2 and words[0] == "remove" and words[1].isdecimal():
        tasks = remove(tasks, int(words[1]))
    elif words == ["clear"]:
        if not any(task["done"] for task in tasks):
            return show(tasks)  # nothing to delete, so no file is written
        tasks = clear(tasks)
    else:
        raise ValueError(__doc__.strip())
    if not file.parent.is_dir():
        raise ValueError(f"There is no folder {file.parent}")
    file.write_text(json.dumps(tasks, indent=2))
    return show(tasks)


if __name__ == "__main__":
    try:
        print(main(sys.argv[1:]))
    except ValueError as error:
        sys.exit(str(error))
