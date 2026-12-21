"""Recommended tasks (UI block U4, idea 3): a catalogue of typical household tasks with sensible minutes and days.

One source for the app (GET /task-templates) and the demo data (scripts/seed_demo.py). The file is read once and
validated as tasks, so a broken entry fails at start-up and in the tests, not in front of a user."""
import json
from functools import cache
from pathlib import Path

from app.schemas import TaskTemplate

CATALOGUE = Path(__file__).resolve().parent.parent / "data" / "task_templates.json"


@cache
def templates() -> tuple[TaskTemplate, ...]:
    entries = json.loads(CATALOGUE.read_text(encoding="utf-8"))["templates"]
    return tuple(TaskTemplate.model_validate(e) for e in entries)


def template(key: str) -> TaskTemplate:
    return next(t for t in templates() if t.key == key)
