"""Pydantic models for the notes API."""
from pydantic import BaseModel


class NoteIn(BaseModel):
    title: str
    body: str = ""


class Note(NoteIn):
    id: int
