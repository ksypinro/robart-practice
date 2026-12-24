# Practice

A small to-do list for the terminal. It exists so that people and agents can practise on real tickets.

```bash
python3 todo.py add "Buy milk"
python3 todo.py count
python3 todo.py find milk
python3 todo.py undo 1
python3 todo.py remove 1
python3 todo.py clear
```

Set `TODO_FILE` to keep the list in another file than `todo.json`:

```bash
TODO_FILE=work.json python3 todo.py add "Buy milk"
```

Run the tests before you commit:

```bash
python3 -m unittest
```

It needs Python 3.9 or newer, and nothing else. The folder `dummy/` holds lines from pretended work.
Drill 1
Drill 2
