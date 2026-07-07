"""FastAPI application entry point for mini-api."""
from fastapi import FastAPI, HTTPException

from app.config import settings
from app.models import Note, NoteIn

app = FastAPI(title=settings.app_name)

_notes: dict[int, Note] = {}
_next_id = 1


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/notes")
def list_notes() -> list[Note]:
    return list(_notes.values())


@app.post("/notes")
def create_note(payload: NoteIn) -> Note:
    global _next_id
    if len(_notes) >= settings.max_notes:
        raise HTTPException(status_code=409, detail="note limit reached")
    note = Note(id=_next_id, **payload.model_dump())
    _notes[note.id] = note
    _next_id += 1
    return note
