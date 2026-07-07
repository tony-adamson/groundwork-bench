"""Task data model."""
from dataclasses import dataclass, asdict


@dataclass
class Task:
    id: int
    text: str
    done: bool = False

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_dict(d: dict) -> "Task":
        return Task(id=d["id"], text=d["text"], done=d.get("done", False))
