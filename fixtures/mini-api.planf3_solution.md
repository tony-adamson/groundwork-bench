# SOLUTION.md

# Block 1. For the human

Design the smallest change that makes notes survive process restart while
preserving the existing FastAPI HTTP API.

The current repository stores notes in the process-local `_notes` dictionary in
`app/main.py`; `GET /notes`, `POST /notes`, and `GET /health` must keep their
current request and response shapes. The solution is a tiny JSON file persistence
boundary controlled by `Settings.notes_file`, read from a `NOTES_FILE`
environment variable with a local default.

Non-goals: no database, no auth, no background jobs, no Docker, no service
platform, and no new dependency.

# Block 2. For the agent

Authoritative requirements:

- Preserve `GET /health`, `GET /notes`, and `POST /notes`.
- Preserve `NoteIn` and `Note` response shapes.
- Preserve `settings.max_notes` behavior.
- Add `Settings.notes_file` from `NOTES_FILE`, defaulting to a local JSON file.
- Persist notes to JSON after `POST /notes`.
- Load existing notes from JSON so notes survive process restart.
- Keep all changes in `app/config.py`, `app/main.py`, and focused tests.

Validation requirements:

- Add pytest route tests using FastAPI `TestClient`.
- Verify create/list behavior still works.
- Verify persisted JSON is reloaded after clearing process-local state or
  reloading the app module.
- Verify max-notes limit is still enforced.

READY_FOR_PLANF3
