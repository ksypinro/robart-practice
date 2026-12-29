# Practice

A small to-do list for the terminal. It exists so that people and agents can practise on real tickets.

```bash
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
```

With `add` and `edit`, a task can have at most 200 characters. Spaces around the text don't count. Longer tasks that are already in the list still work.

`append` adds words to the end of the text of a task, with a space between. The whole text follows the same rules as with `edit`.

`copy` adds the text of a finished task as a new open task, without its star and due date. The text follows the same rules as with `add`.

`postpone` moves the due date of a task later by a number of days, counted from its current due date. A task without a due date can't be postponed.

`progress` shows how much of the list is done, such as `[###-------] 30%`. The percentage is rounded down, so 100% only appears when every task is done.

`week` shows the open tasks that are due from today until six days from now.

`import` adds each line of a text file as an open task and skips empty lines. If one line is refused, nothing is added.

A word that starts with `#`, such as `#home`, is a tag. `tags` shows each tag of the open tasks with the number of open tasks that have it.

`list "#home"` shows only the tasks with this tag, open and finished. Keep the quotes: without them, many terminals ignore everything after the `#`, and you see the whole list.

`count "#home"` counts only the tasks with this tag, open and finished.

`progress "#home"` shows how much of the tasks with this tag is done, open and finished tasks counted together.

`rename "#home" "#house"` changes a tag in every task that has it, open and finished. If other tasks already have the new tag, the two groups become one.

Set `TODO_FILE` to keep the list in another file than `todo.json`:

```bash
TODO_FILE=work.json python3 todo.py add "Buy milk"
```

If the list can't be saved, you see "The list can't be saved", and the old list stays as it was. A crash while saving never leaves half a file.

Before each change, the old list is copied to a file with `.bak` behind its name, such as `todo.json.bak`. It replaces the backup before it. If the backup can't be written, the list isn't changed.

`restore` brings the list back from this backup, also when the list is damaged or missing. The list from just before becomes the new backup, so a second `restore` takes the first one back.

Run the tests before you commit:

```bash
python3 -m unittest
```

It needs Python 3.9 or newer, and nothing else. The folder `dummy/` holds lines from pretended work.
