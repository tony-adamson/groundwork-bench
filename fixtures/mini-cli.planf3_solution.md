# SOLUTION.md

# Block 1. For the human

Design the smallest change that adds optional due dates to the todo CLI while
preserving the existing argparse command shape and JSON file storage.

The current repository stores `Task` objects as dictionaries in the JSON file
selected by `MINI_TODO_PATH`. The solution extends the dataclass with a
backward-compatible optional `due` string in `YYYY-MM-DD` format and adds
filtering flags to `todo list`.

Non-goals: no Click, no Typer, no database, no HTTP API, no background service,
and no new dependency.

# Block 2. For the agent

Authoritative requirements:

- Preserve the `todo` console script and `python -m cli.todo` entry point.
- Preserve `argparse` and standard-library-only implementation.
- Preserve JSON storage and `MINI_TODO_PATH`.
- Add optional `--due YYYY-MM-DD` to `todo add`.
- Store `Task.due` as `str | None`.
- Keep `Task.from_dict()` backward-compatible with old JSON missing `due`.
- Add `todo list --overdue` and `todo list --open`.
- Preserve `todo done <id>`.

Validation requirements:

- Add CLI tests that use a temporary `MINI_TODO_PATH`.
- Verify adding a task with a due date writes JSON.
- Verify old JSON without `due` still loads.
- Verify `--overdue` filters unfinished tasks due before today.
- Verify `--open` hides completed tasks.

READY_FOR_PLANF3
