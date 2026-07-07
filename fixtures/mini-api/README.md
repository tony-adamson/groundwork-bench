# mini-api

A tiny FastAPI service that manages an in-memory list of notes.

## Run

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

## Endpoints

- `GET /health` — liveness probe.
- `GET /notes` — list all notes.
- `POST /notes` — create a note from a JSON body.

State is kept in a process-local dictionary; there is no database.
