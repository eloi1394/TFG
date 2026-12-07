"""Weekdays: 0 = Monday ... 6 = Sunday. The API uses a list of weekdays; the database stores a task's allowed days
as a bit mask (`days_mask`, one bit per day, Monday = 1)."""
from app.models import Frequency, Task
from app.solver import DAY_NAMES as DAY_SHORT
from app.solver import DAYS

DAY_LONG = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")

__all__ = ["DAYS", "DAY_LONG", "DAY_SHORT", "days_in_mask", "days_to_mask", "task_minutes"]


def days_to_mask(days: list[int]) -> int:
    mask = 0
    for d in days:
        mask |= 1 << d
    return mask


def days_in_mask(days_mask: int) -> list[int]:
    return [d for d in range(DAYS) if days_mask & (1 << d)]


def task_minutes(task: Task) -> int:
    """Minutes a task adds to the week: once = one occurrence; each_day = one per allowed day."""
    occurrences = len(days_in_mask(task.days_mask)) if task.frequency == Frequency.each_day else 1
    return task.duration_min * occurrences
