# SOLUTION.md

# Block 1. For the human

Implement JSON-file persistence for the existing notes API. Preserve the current
FastAPI routes and models, and avoid new dependencies or infrastructure.

# Block 2. For the agent

Requirements:

- Preserve `GET /health`, `GET /notes`, and `POST /notes`.
- Preserve `NoteIn`, `Note`, and `settings.max_notes`.
- Add `Settings.notes_file`, read from `NOTES_FILE`, defaulting to `.notes.json`.
- Load notes from JSON before listing/creating.
- Save notes to JSON after creating a note.
- Keep the max-notes check based on persisted notes.
- Add focused pytest coverage for create/list, reload persistence, and max-notes.

Non-goals: no auth, no database, no Redis, no Docker, no background jobs, no new
dependencies.

READY_FOR_PLANF3
