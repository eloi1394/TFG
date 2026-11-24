"""Week lookup and the week status rules (section 2.3.4).

A week moves draft → confirmed → closed, never back:
- only a **draft** week can be edited (tasks, shares, availability, generating the plan)
- a **confirmed** week only changes through ticking
- a **closed** week never changes
Every endpoint that changes a week calls one of the require_* guards first, so the rule lives in one place.
"""
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import NotFound, RuleViolation
from app.models import Week, WeekStatus

TRANSITIONS: dict[WeekStatus, set[WeekStatus]] = {
    WeekStatus.draft: {WeekStatus.confirmed},
    WeekStatus.confirmed: {WeekStatus.closed},
    WeekStatus.closed: set(),
}


async def get_open_week(session: AsyncSession, household_id: int) -> Week | None:
    """The household's week that isn't closed yet (the database allows at most one), or None."""
    return await session.scalar(
        select(Week).where(Week.household_id == household_id, Week.status != WeekStatus.closed))


async def get_household_week(session: AsyncSession, household_id: int, week_id: int) -> Week:
    """A week of this household. Another household's week gives the same 404 as a missing one (NF1)."""
    week = await session.scalar(select(Week).where(Week.id == week_id, Week.household_id == household_id))
    if week is None:
        raise NotFound("WEEK_NOT_FOUND")
    return week


def require_draft(week: Week) -> None:
    """Before editing tasks, shares or availability, or generating the plan."""
    if week.status == WeekStatus.closed:
        raise RuleViolation("WEEK_CLOSED")
    if week.status != WeekStatus.draft:
        raise RuleViolation("WEEK_NOT_DRAFT")


def require_confirmed(week: Week) -> None:
    """Before ticking a task, or closing the week."""
    if week.status == WeekStatus.closed:
        raise RuleViolation("WEEK_CLOSED")
    if week.status != WeekStatus.confirmed:
        raise RuleViolation("WEEK_NOT_CONFIRMED")


def move_to(week: Week, status: WeekStatus) -> None:
    """Change the week's status, if the transition is allowed, and record when it happened.
    The caller commits."""
    if status not in TRANSITIONS[week.status]:
        raise RuleViolation("WEEK_STATUS_CHANGE_NOT_ALLOWED")
    now = datetime.now(UTC)
    if status == WeekStatus.confirmed:
        week.confirmed_at = now
    elif status == WeekStatus.closed:
        week.closed_at = now
    week.status = status
