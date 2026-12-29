"""A small to-do list for the terminal.

python3 todo.py add "Buy milk"
python3 todo.py add "Buy milk" --due 2027-01-31
python3 todo.py add "Buy milk" --star
python3 todo.py edit 1 "Buy bread"
python3 todo.py append 1 "and bread"
python3 todo.py due 1 2027-02-01
python3 todo.py due 1 none
python3 todo.py due 1 today
python3 todo.py due 1 tomorrow
python3 todo.py postpone 1 7
python3 todo.py list
python3 todo.py list --open
python3 todo.py list --done
python3 todo.py list --star
python3 todo.py next
python3 todo.py show 1
python3 todo.py count
python3 todo.py count "#home"
python3 todo.py progress
python3 todo.py progress "#home"
python3 todo.py find milk
python3 todo.py done 1
python3 todo.py done 1 3
python3 todo.py done all
python3 todo.py undo 1
python3 todo.py undo all
python3 todo.py copy 1
python3 todo.py remove 1
python3 todo.py remove 1 3
python3 todo.py star 1
python3 todo.py move 3 1
python3 todo.py swap 1 3
python3 todo.py overdue
python3 todo.py today
python3 todo.py week
python3 todo.py list --by-due
python3 todo.py export tasks.md
python3 todo.py import tasks.txt
python3 todo.py tags
python3 todo.py list "#home"
python3 todo.py rename "#home" "#house"
python3 todo.py restore
python3 todo.py help
"""

import json
import os
import re
import stat
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

FILE = Path(os.environ.get("TODO_FILE") or "todo.json")
DAYS_AHEAD = {"today": 0, "tomorrow": 1}  # the words that due takes for a date


def load(file):
    if not file.exists():
        return []
    try:
        return json.loads(file.read_text())
    except ValueError:  # not JSON, or not even text
        raise ValueError("todo.json is damaged. Move it away to start a new list") from None


def temporary(target):
    return target.with_name(target.name + ".tmp")


def replace_file(target, content, mode):
    """Write content to a temporary file next to target, and then put that file in its place in one step.

    content is text or bytes. With a mode, the file gets these permissions.
    """
    temp = temporary(target)
    try:
        temp.unlink(missing_ok=True)  # left behind by a crash
        with temp.open("xb" if isinstance(content, bytes) else "x") as out:
            if mode is not None:
                temp.chmod(mode)  # before the tasks are in it, so that a private list stays private
            out.write(content)
            out.flush()
            os.fsync(out.fileno())
        os.replace(temp, target)
    except OSError:
        try:
            temp.unlink(missing_ok=True)
        except OSError:
            pass  # the message about the list matters more
        raise


def save(tasks, file):
    """Copy the old list, if there is one, to a backup with .bak behind its name, and then write the new list."""
    target = Path(os.path.realpath(file))  # so that a symbolic link stays, and the file it points to is replaced
    backup = Path(os.path.realpath(file.with_name(file.name + ".bak")))
    try:
        temporary(target).unlink(missing_ok=True)  # left behind by a crash, even if the backup fails
        try:
            mode = stat.S_IMODE(target.stat().st_mode)
        except FileNotFoundError:
            mode = None  # a new list
        if mode is not None:
            for path in (target, backup):
                if path.exists() and not os.access(path, os.W_OK):
                    raise PermissionError  # os.replace would replace a write-protected file all the same
            replace_file(backup, target.read_bytes(), mode)
        replace_file(target, json.dumps(tasks, indent=2), mode)
    except OSError:
        raise ValueError("The list can't be saved") from None


def restore(file):
    """Save the tasks of the backup as the list, and show it. The list from just before becomes the new backup."""
    backup = file.with_name(file.name + ".bak")
    if not backup.is_file():
        raise ValueError("There is no backup")
    try:
        tasks = load(backup)
    except ValueError:
        raise ValueError(f"{backup.name} is damaged. The list was not changed") from None
    save(tasks, file)  # the list is not read first, so this also works when it is damaged
    return show(tasks)


def is_date(word):
    """Say if word is a real calendar date, written as YYYY-MM-DD."""
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", word):
        return False
    try:
        date.fromisoformat(word)
    except ValueError:  # no such day, such as 30 February
        return False
    return True


def add(tasks, text, due=None, important=False):
    """Append a new task."""
    if not text.strip():
        raise ValueError("A task needs some text")
    text = text.strip()
    if len(text) > 200:
        raise ValueError("A task can have at most 200 characters")
    for task in tasks:
        if not task["done"] and task["text"].casefold() == text.casefold():
            raise ValueError(f'"{task["text"]}" is already on the list')
    new = {"text": text, "done": False}
    if due:
        new["due"] = due
    if important:
        new["important"] = True
    return [*tasks, new]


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


def copy(tasks, word):
    """Add the text of a finished task as a new open task. word is its number as typed. The first one has number 1."""
    number = int(word)
    if not 1 <= number <= len(tasks):
        raise ValueError(f"There is no task {word}")
    if not tasks[number - 1]["done"]:
        raise ValueError(f"Task {word} is not finished")
    return add(tasks, tasks[number - 1]["text"])  # only the text, so the star and the due date are left behind


def remove(tasks, number):
    """Delete a task for good. The first one has number 1."""
    if not 1 <= number <= len(tasks):
        raise ValueError(f"There is no task {number}")
    return [task for i, task in enumerate(tasks, 1) if i != number]


def star(tasks, number):
    """Mark a task as important, or take the mark away if it has one. The first one has number 1."""
    if not 1 <= number <= len(tasks):
        raise ValueError(f"There is no task {number}")
    task = dict(tasks[number - 1])
    if not task.pop("important", False):
        task["important"] = True
    return [*tasks[:number - 1], task, *tasks[number:]]


def move(tasks, number, place):
    """Give a task the number place, and let the others make room. The first one has number 1."""
    for wanted in (number, place):
        if not 1 <= wanted <= len(tasks):
            raise ValueError(f"There is no task {wanted}")
    others = remove(tasks, number)
    return [*others[:place - 1], tasks[number - 1], *others[place - 1:]]


def swap(tasks, first, second):
    """Let two tasks change places. The first one has number 1."""
    for wanted in (first, second):
        if not 1 <= wanted <= len(tasks):
            raise ValueError(f"There is no task {wanted}")
    changed = list(tasks)
    changed[first - 1], changed[second - 1] = tasks[second - 1], tasks[first - 1]
    return changed


def edit(tasks, number, text):
    """Replace the text of a task. The first one has number 1."""
    others = remove(tasks, number)  # says first if there is no such task
    new = add(others, text)[-1]["text"]  # the rules for a new task
    return [{**task, "text": new} if i == number else task for i, task in enumerate(tasks, 1)]


def append(tasks, number, words):
    """Add words to the end of the text of a task, with a space between. The first one has number 1."""
    if not 1 <= number <= len(tasks):
        raise ValueError(f"There is no task {number}")
    if not words.strip():
        raise ValueError("A task needs some text")  # the old text would hide from edit that there are no words
    return edit(tasks, number, f"{tasks[number - 1]['text']} {words.strip()}")


def set_due(tasks, number, due):
    """Give a task the due date due, or with None take its date away. The first one has number 1."""
    if not 1 <= number <= len(tasks):
        raise ValueError(f"There is no task {number}")
    task = dict(tasks[number - 1])
    if due:
        task["due"] = due
    else:
        task.pop("due", None)
    return [*tasks[:number - 1], task, *tasks[number:]]


def due_date(word):
    """The due date that word stands for in due: a date written as YYYY-MM-DD, or None for none."""
    if word in DAYS_AHEAD:
        return (date.today() + timedelta(days=DAYS_AHEAD[word])).isoformat()
    return None if word == "none" else word


def postpone(tasks, task_word, days_word):
    """Move the due date of a task some days later. The first one has number 1.

    Both words are written with the digits 0 to 9, as typed, and days_word is not 0.
    """
    # int refuses thousands of digits, so the length is checked before it
    number = task_word.lstrip("0") or "0"
    if len(number) > len(str(len(tasks))) or not 1 <= int(number) <= len(tasks):
        raise ValueError(f"There is no task {number}")
    due = tasks[int(number) - 1].get("due")
    # a file that was changed by hand can hold anything as the due date
    if not isinstance(due, str) or not is_date(due):
        raise ValueError(f"Task {number} has no due date")
    old = date.fromisoformat(due)
    days = days_word.lstrip("0")
    if len(days) > 7 or int(days) > (date.max - old).days:  # the whole calendar has less than 10 million days
        raise ValueError("The new due date is too late")
    return set_due(tasks, int(number), (old + timedelta(days=int(days))).isoformat())


def in_order(tasks):
    """Pair each task with the number of its place in the file, the open tasks first, then the finished ones."""
    return sorted(enumerate(tasks, 1), key=lambda item: item[1]["done"])


def written(task):
    """A task as list shows it, without its number."""
    return (
        f"[{'x' if task['done'] else ' '}] {'! ' if task.get('important') else ''}{task['text']}"
        + (f" (due {task['due']})" if "due" in task else "")
    )


def show(tasks, text="", nothing="Nothing to do", only_open=False, keep=lambda task: True):
    """List the open tasks first, then the finished ones. Each task keeps the number of its place in the file.

    Only the tasks that contain text are listed, in capitals or not. With only_open, finished tasks are left out.
    Of those, only the tasks for which keep says yes are listed.
    """
    found = [(i, t) for i, t in in_order(tasks) if text.casefold() in t["text"].casefold() and keep(t)]
    if only_open:
        found = [(i, t) for i, t in found if not t["done"]]
    lines = [f"{i}. {written(t)}" for i, t in found]
    return "\n".join(lines) or nothing


def first_open(tasks):
    """Show only the open task with the lowest number, as list shows it."""
    for number, task in enumerate(tasks, 1):
        if not task["done"]:
            return show(tasks[:number], only_open=True)  # this is the only open one there, and keeps its number
    return "Nothing to do"


def single(tasks, number):
    """Show only the task with this number, as list shows it. The first one has number 1."""
    if not 1 <= number <= len(tasks):
        raise ValueError(f"There is no task {number}")
    return f"{number}. {written(tasks[number - 1])}"


def overdue(tasks):
    """List the open tasks that were due before today."""
    today = date.today()

    def late(task):
        due = task.get("due")
        # a file that was changed by hand can hold anything as the due date
        return isinstance(due, str) and is_date(due) and date.fromisoformat(due) < today

    return show(tasks, nothing="Nothing overdue", only_open=True, keep=late)


def due_today(tasks):
    """List the open tasks that are due today."""
    today = date.today().isoformat()
    # only a real date written as YYYY-MM-DD can be equal to this, so nothing else has to be checked
    return show(tasks, nothing="Nothing due today", only_open=True, keep=lambda task: task.get("due") == today)


def due_this_week(tasks):
    """List the open tasks that are due from today until six days from now."""
    today = date.today()

    def soon(task):
        due = task.get("due")
        # a file that was changed by hand can hold anything as the due date
        return isinstance(due, str) and is_date(due) and 0 <= (date.fromisoformat(due) - today).days <= 6

    return show(tasks, nothing="Nothing due this week", only_open=True, keep=soon)


def by_due(tasks):
    """List the open tasks by due date, the earliest first, and then those without one. Numbers stay as in list."""
    found = sorted(
        ((i, t) for i, t in enumerate(tasks, 1) if not t["done"]),
        key=lambda item: ("due" not in item[1], item[1].get("due", "")),  # equal ones stay in the order of the file
    )
    return "\n".join(f"{i}. {written(t)}" for i, t in found) or "Nothing to do"


def find(tasks, text):
    """List the tasks that contain text."""
    if not text.strip():
        raise ValueError("Search for some text")
    return show(tasks, text, "Nothing found")


def count(tasks):
    """Say in one line how many tasks are open and how many are done."""
    done = sum(task["done"] for task in tasks)
    return f"{len(tasks) - done} open, {done} done"


def progress(tasks, nothing="Nothing to do"):
    """Show in one line, as a bar and a percentage, how many of the tasks are done. Without tasks, return nothing."""
    if not tasks:
        return nothing
    percent = 100 * sum(task["done"] for task in tasks) // len(tasks)  # whole numbers only, so always rounded down
    return f"[{'#' * (percent // 10):-<10}] {percent}%"


def tags_of(text):
    """The tags in text, in small letters. A tag is a word that starts with # and has more after it."""
    words = re.split(r"[ \r\n]+", text.lower())
    return {word for word in words if len(word) > 1 and word.startswith("#")}  # a set: each tag once


def is_tag(word):
    """Say if word is one tag and nothing else."""
    return tags_of(word) == {word.lower()}


def has_tag(task, tag):
    """Say if the task has this tag, in capitals or not."""
    return tag.lower() in tags_of(task["text"])


def tagged(tasks, tag):
    """List the tasks with this tag."""
    return show(tasks, nothing="Nothing found", keep=lambda task: has_tag(task, tag))


def tags(tasks):
    """Say for each tag how many open tasks have it."""
    found = Counter()
    for task in tasks:
        if not task["done"]:
            found.update(tags_of(task["text"]))
    return "\n".join(f"{tag} {number}" for tag, number in sorted(found.items())) or "Nothing found"


def rename(tasks, old, new):
    """Change the tag old into the tag new in every task that has it. old is found in capitals or not."""
    changed = []
    for task in tasks:
        parts = re.split(r"([ \r\n]+)", task["text"])  # in brackets, so the spaces and line breaks are kept
        changed.append({**task, "text": "".join(new if part.lower() == old.lower() else part for part in parts)})
    if any(len(after["text"]) > 200 for before, after in zip(tasks, changed) if after != before):
        raise ValueError("A task can have at most 200 characters")
    first = {}  # for each new text of an open task: the old and the new text of the lowest-numbered one
    for before, after in zip(tasks, changed):
        if not after["done"]:
            was = before["text"].casefold()
            other, text = first.setdefault(after["text"].casefold(), (was, after["text"]))
            if other != was:
                raise ValueError(f'"{text}" is already on the list')
    return changed


def export(tasks, name):
    """Write the list as a Markdown checklist into a new file called name. Nothing that is there is touched."""
    if not tasks:
        return "Nothing to do"
    cant = f"{name} can't be written"
    try:
        data = "".join(f"- {written(task)}\n" for _, task in in_order(tasks)).encode()  # before there is a file
        out = open(name, "xb")  # x: only a new file
    except (OSError, ValueError) as error:  # ValueError: a text that UTF-8 can't hold
        if os.path.lexists(name):
            raise ValueError(f"{name} already exists") from None
        folder = Path(name).parent
        if isinstance(error, (FileNotFoundError, NotADirectoryError)) and not os.path.isdir(folder):
            raise ValueError(f"There is no folder {folder}") from None
        raise ValueError(cant) from None
    try:
        with out:
            out.write(data)
    except OSError:
        try:
            os.unlink(name)  # half a file would stand in the way of the next try
        except OSError:
            pass  # the message about the export matters more
        raise ValueError(cant) from None
    return f"Exported to {name}"


def lines_to_import(name):
    """Read the lines of the UTF-8 text file called name, without those that are empty or have only spaces."""
    try:
        with open(name, encoding="utf-8") as source:
            text = source.read().removeprefix("\ufeff")  # some editors start a file with this invisible mark
    except (OSError, ValueError):  # ValueError: not UTF-8 text
        raise ValueError(f"{name} can't be read") from None
    return [line for line in text.split("\n") if line.strip()]  # not splitlines, which also splits at a form feed


def main(words, file=FILE):
    """Carry out one command, and return what to print."""
    if words == ["restore"]:
        return restore(file)  # before the list is read, which fails if it is damaged
    tasks = load(file)
    if words == ["help"]:
        return __doc__.strip()
    if words == ["list"]:
        return show(tasks)
    if words == ["list", "--open"]:
        return show(tasks, only_open=True)
    if words == ["list", "--done"]:
        return show(tasks, nothing="Nothing found", keep=lambda task: task["done"])
    if words == ["list", "--star"]:
        return show(tasks, nothing="Nothing found", keep=lambda task: task.get("important"))
    if words == ["list", "--by-due"]:
        return by_due(tasks)
    if len(words) == 2 and words[0] == "list" and is_tag(words[1]):
        return tagged(tasks, words[1])
    if words == ["next"]:
        return first_open(tasks)
    if len(words) == 2 and words[0] == "show" and words[1].isdecimal():
        return single(tasks, int(words[1]))
    if words == ["count"]:
        return count(tasks)
    if len(words) == 2 and words[0] == "count" and is_tag(words[1]):
        return count([task for task in tasks if has_tag(task, words[1])])
    if words == ["progress"]:
        return progress(tasks)
    if len(words) == 2 and words[0] == "progress" and is_tag(words[1]):
        return progress([task for task in tasks if has_tag(task, words[1])], "Nothing found")
    if words == ["overdue"]:
        return overdue(tasks)
    if words == ["today"]:
        return due_today(tasks)
    if words == ["week"]:
        return due_this_week(tasks)
    if words == ["tags"]:
        return tags(tasks)
    if len(words) == 2 and words[0] == "export" and words[1]:
        return export(tasks, words[1])
    if len(words) == 2 and words[0] == "find":
        return find(tasks, words[1])
    if len(words) == 2 and words[0] == "add":
        tasks = add(tasks, words[1])
    elif len(words) == 4 and words[0] == "add" and words[2] == "--due":
        if not is_date(words[3]):
            raise ValueError("A due date must be a real date like 2027-01-31")  # before the rules for the text
        tasks = add(tasks, words[1], words[3])
    elif len(words) == 3 and words[0] == "add" and words[2] == "--star":
        tasks = add(tasks, words[1], important=True)
    elif len(words) == 3 and words[0] == "edit" and words[1].isdecimal():
        tasks = edit(tasks, int(words[1]), words[2])
    elif len(words) == 3 and words[0] == "append" and words[1].isdecimal():
        tasks = append(tasks, int(words[1]), words[2])
    elif len(words) == 3 and words[0] == "due" and words[1].isdecimal() and (
        words[2] == "none" or words[2] in DAYS_AHEAD or is_date(words[2])
    ):
        changed = set_due(tasks, int(words[1]), due_date(words[2]))
        if changed == tasks:
            return show(tasks)  # the date is already like that, so nothing is written
        tasks = changed
    elif len(words) == 3 and words[0] == "postpone" and all(
        re.fullmatch(r"[0-9]+", word) for word in words[1:]
    ) and words[2].strip("0"):  # 0 days, however it is written, is not a number of days
        tasks = postpone(tasks, words[1], words[2])
    elif len(words) == 3 and words[0] == "rename" and is_tag(words[1]) and is_tag(words[2]):
        if not any(has_tag(task, words[1]) for task in tasks):
            return "Nothing found"
        changed = rename(tasks, words[1], words[2])
        if changed == tasks:
            return show(tasks)  # every text is already like that, so nothing is written
        tasks = changed
    elif len(words) == 2 and words[0] == "import" and words[1]:
        lines = lines_to_import(words[1])
        if not lines:
            return show(tasks)  # nothing to add, so nothing is written
        for line in lines:
            tasks = add(tasks, line)  # a refused line stops here, before anything is saved
    elif words == ["done", "all"]:
        if all(task["done"] for task in tasks):
            return show(tasks)  # nothing to finish, so nothing is written
        tasks = [{**task, "done": True} for task in tasks]
    elif len(words) >= 2 and words[0] == "done" and all(word.isdigit() for word in words[1:]):
        for word in words[1:]:
            tasks = finish(tasks, int(word))  # a wrong number stops here, before anything is saved
    elif words == ["undo", "all"]:
        if not any(task["done"] for task in tasks):
            return show(tasks)  # nothing to open again, so nothing is written
        tasks = [{**task, "done": False} for task in tasks]
    elif len(words) == 2 and words[0] == "undo" and words[1].isdecimal():
        tasks = reopen(tasks, int(words[1]))
    elif len(words) == 2 and words[0] == "copy" and words[1].isdecimal():
        tasks = copy(tasks, words[1])
    elif len(words) >= 2 and words[0] == "remove" and all(word.isdecimal() for word in words[1:]):
        numbers = [int(word) for word in words[1:]]
        for number in numbers:
            remove(tasks, number)  # a wrong number stops here, the first one as typed, before anything is saved
        for number in sorted(set(numbers), reverse=True):  # from the end, so that the other numbers stay right
            tasks = remove(tasks, number)
    elif len(words) == 2 and words[0] == "star" and words[1].isdecimal():
        tasks = star(tasks, int(words[1]))
    elif len(words) == 3 and words[0] == "move" and words[1].isdecimal() and words[2].isdecimal():
        tasks = move(tasks, int(words[1]), int(words[2]))
    elif len(words) == 3 and words[0] == "swap" and words[1].isdecimal() and words[2].isdecimal():
        changed = swap(tasks, int(words[1]), int(words[2]))
        if changed == tasks:
            return show(tasks)  # the order is already like that, so nothing is written
        tasks = changed
    else:
        raise ValueError(__doc__.strip())
    if not file.parent.is_dir():
        raise ValueError(f"There is no folder {file.parent}")
    save(tasks, file)
    return show(tasks)


if __name__ == "__main__":
    try:
        print(main(sys.argv[1:]))
    except ValueError as error:
        sys.exit(str(error))
