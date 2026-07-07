"""JSON-file backed task store."""
import json
import os
from pathlib import Path

from cli.models import Task


def _store_path() -> Path:
    return Path(os.environ.get("MINI_TODO_PATH", str(Path.home() / ".mini_todo.json")))


def load_tasks() -> list[Task]:
    path = _store_path()
    if not path.exists():
        return []
    raw = json.loads(path.read_text())
    return [Task.from_dict(item) for item in raw]


def save_tasks(tasks: list[Task]) -> None:
    path = _store_path()
    path.write_text(json.dumps([t.to_dict() for t in tasks], indent=2))
