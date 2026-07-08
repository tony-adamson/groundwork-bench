# SOLUTION.md

# Block 1. For the human

Implement optional due dates for the existing todo CLI. Preserve argparse, JSON
storage, `MINI_TODO_PATH`, and all current commands.

# Block 2. For the agent

Requirements:

- Add `Task.due: str | None = None`.
- Keep `Task.from_dict()` compatible with old JSON that has no `due`.
- Add `todo add TEXT --due YYYY-MM-DD`.
- Add `todo list --overdue` for unfinished tasks due before today.
- Add `todo list --open` for unfinished tasks.
- Preserve `todo done ID`, JSON storage, and `MINI_TODO_PATH`.
- Add focused CLI tests with a temporary `MINI_TODO_PATH`.

Non-goals: no Click, no Typer, no database, no HTTP API, no new dependencies.

READY_FOR_PLANF3
