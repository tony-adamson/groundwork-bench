Design the smallest change that adds due dates to todo items and lets users
list overdue or still-open tasks while preserving the existing JSON storage and
CLI entry points.

Keep the solution intentionally small. Do not replace argparse with Click or
Typer, do not add a database, do not add HTTP APIs, and do not add new runtime
dependencies. The design must preserve compatibility with old JSON task files
that do not have due date fields.
