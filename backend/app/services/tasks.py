"""The week's tasks (US8-US10, S4): create, edit, delete, and repeat last week's.

Only admins change tasks, and only in a draft week (section 2.3.4). The API works with a list of weekdays
(0 = Monday); the database stores them as a bit mask (`days_mask`, Monday = 1).
"""
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import NotFound, RuleViolation
from app.models import Frequency, Task, Week, WeekMember
from app.services.weeks import days_in_mask, discard_plan, require_draft


def days_to_mask(days: list[int]) -> int:
    mask = 0
    for d in days:
        mask |= 1 << d
    return mask


async def list_tasks(session: AsyncSession, week: Week) -> list[Task]:
    return list((await session.scalars(select(Task).where(Task.week_id == week.id).order_by(Task.id))).all())


async def _get_task(session: AsyncSession, week: Week, task_id: int) -> Task:
    task = await session.scalar(select(Task).where(Task.id == task_id, Task.week_id == week.id))
    if task is None:  # not in this week (or in another household's): the same 404 (NF1)
        raise NotFound("TASK_NOT_FOUND")
    return task


async def _check_pin(session: AsyncSession, week: Week, pinned_user_id: uuid.UUID | None) -> None:
    if pinned_user_id is not None and await session.get(WeekMember, (week.id, pinned_user_id)) is None:
        raise RuleViolation("PINNED_MEMBER_NOT_IN_WEEK")


def _apply(task: Task, name: str, duration_min: int, frequency: Frequency, days: list[int],
           pinned_user_id: uuid.UUID | None) -> None:
    task.name = name.strip()
    task.duration_min = duration_min
    task.frequency = frequency
    task.days_mask = days_to_mask(days)
    task.pinned_user_id = pinned_user_id


async def create_task(session: AsyncSession, week: Week, **fields) -> Task:
    require_draft(week)
    await discard_plan(session, week)
    await _check_pin(session, week, fields["pinned_user_id"])
    task = Task(week_id=week.id)
    _apply(task, **fields)
    session.add(task)
    await session.commit()
    return task


async def update_task(session: AsyncSession, week: Week, task_id: int, **fields) -> Task:
    require_draft(week)
    await discard_plan(session, week)
    task = await _get_task(session, week, task_id)
    await _check_pin(session, week, fields["pinned_user_id"])
    _apply(task, **fields)
    await session.commit()
    return task


async def delete_task(session: AsyncSession, week: Week, task_id: int) -> None:
    require_draft(week)
    await discard_plan(session, week)
    await session.delete(await _get_task(session, week, task_id))
    await session.commit()


async def copy_tasks_from_previous_week(session: AsyncSession, week: Week) -> int:
    """US10: copy the tasks of the household's most recent earlier week into this (new, draft) week.
    Each copy remembers its original (`copied_from_id`). A pin is kept only if that person is in the new week.
    Returns how many tasks were copied. The caller commits."""
    previous_week_id: int | None = await session.scalar(
        select(Week.id).where(Week.household_id == week.household_id, Week.start_date < week.start_date)
        .order_by(Week.start_date.desc()).limit(1))
    if previous_week_id is None:
        return 0
    in_week = set((await session.scalars(select(WeekMember.user_id).where(WeekMember.week_id == week.id))).all())
    originals = (await session.scalars(select(Task).where(Task.week_id == previous_week_id).order_by(Task.id))).all()
    for t in originals:
        session.add(Task(week_id=week.id, name=t.name, duration_min=t.duration_min, frequency=t.frequency,
                         days_mask=t.days_mask, copied_from_id=t.id,
                         pinned_user_id=t.pinned_user_id if t.pinned_user_id in in_week else None))
    return len(originals)


def task_days(task: Task) -> list[int]:
    return days_in_mask(task.days_mask)
