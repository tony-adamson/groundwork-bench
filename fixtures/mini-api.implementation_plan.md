# Implementation plan: mini-api JSON persistence

# Block 1. For the human

Status: `READY_FOR_BUILD`.

Add a small JSON persistence boundary to `mini-api` so notes survive restart.
Keep the FastAPI routes and models unchanged. Use `NOTES_FILE` through
`Settings.notes_file`, and add focused route tests.

# Block 2. For the agent

## Requirements

- Preserve `GET /health`, `GET /notes`, `POST /notes`.
- Preserve `NoteIn`, `Note`, and `settings.max_notes`.
- Add `Settings.notes_file` from `NOTES_FILE`, default `.notes.json`.
- In `app/main.py`, load notes from JSON before list/create and save after
  create.
- Store JSON as a list of note dictionaries compatible with `Note`.
- Add tests for create/list, reload persistence, and max-notes.

## Minimality

- No new dependencies.
- No database/auth/background jobs/Docker.
- No route shape changes.

## Phases

1. Update `app/config.py` with `notes_file`.
2. Update `app/main.py` with load/save helpers and route integration.
3. Add focused tests under `tests/`.

## Validation commands

```bash
python -m pytest -q
```

## Stop conditions

Stop if persistence requires a database, a new dependency, a public API change,
or a change outside the fixture repository.
