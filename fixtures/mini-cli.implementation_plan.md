# Implementation plan: mini-cli due dates

# Block 1. For the human

Status: `READY_FOR_BUILD`.

Add optional due dates and list filters to the existing argparse todo CLI.
Preserve JSON storage, `MINI_TODO_PATH`, and the current add/list/done commands.

# Block 2. For the agent

## Requirements

- Add optional `Task.due: str | None = None`.
- Keep `Task.from_dict()` backward-compatible with old JSON missing `due`.
- Add `todo add TEXT --due YYYY-MM-DD`.
- Validate due dates with standard-library date parsing.
- Add `todo list --overdue` for unfinished tasks due before today.
- Add `todo list --open` for unfinished tasks.
- Preserve `todo done ID`, JSON storage, and `MINI_TODO_PATH`.
- Add CLI tests with a temporary `MINI_TODO_PATH`.

## Minimality

- No new dependencies.
- No Click/Typer/database/HTTP API.
- No storage format rewrite beyond optional `due`.

## Phases

1. Update `cli/models.py` for optional `due` and backward-compatible loading.
2. Update `cli/todo.py` parser and list filtering.
3. Add focused tests under `tests/`.

## Validation commands

```bash
python -m pytest -q
```

## Stop conditions

Stop if the change requires a dependency, a new storage backend, an entry-point
change, or a change outside the fixture repository.
