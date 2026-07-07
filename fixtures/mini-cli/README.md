# mini-cli

A tiny command-line todo manager built with `argparse` and the Python
standard library. Tasks are stored as JSON on disk.

## Usage

```bash
python -m cli.todo add "buy milk"
python -m cli.todo list
python -m cli.todo done 1
```

Tasks are persisted to `~/.mini_todo.json` (override with `MINI_TODO_PATH`).
No third-party dependencies are required.
