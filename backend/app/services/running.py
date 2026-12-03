"""Running the week (UC3, US23-US25): ticking tasks, closing the week, and the week's results.

A confirmed week only changes through ticking (section 2.3.4). Closing makes it read-only for good. Results are
calculated from the assignments every time they're read, never stored (CA2 section 2.3.5): a closed week can't
change, so they're always the same.
"""
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import Forbidden, NotFound, RuleViolation
from app.models import Assignment, Task, User, Week, WeekMember, WeekStatus
from app.services import planning
from app.services.weeks import move_to, require_confirmed


async def tick(session: AsyncSession, week: Week, assignment_id: int, user_id: uuid.UUID, done: bool) -> Assignment:
    """US23: a member ticks (or unticks) one of their own tasks while the week is confirmed.
    404 ASSIGNMENT_NOT_FOUND (not in this week), 403 NOT_YOUR_TASK (UC3 A1), 409 WEEK_NOT_CONFIRMED / WEEK_CLOSED."""
    assignment = await session.scalar(
        select(Assignment).join(Task, Assignment.task_id == Task.id)
        .where(Assignment.id == assignment_id, Task.week_id == week.id))
    if assignment is None:
        raise NotFound("ASSIGNMENT_NOT_FOUND")
    require_confirmed(week)
    if assignment.user_id != user_id:
        raise Forbidden("NOT_YOUR_TASK")
    assignment.done = done
    assignment.done_at = datetime.now(UTC) if done else None
    await session.commit()
    return assignment


async def close(session: AsyncSession, week: Week) -> Week:
    """UC3 step 4 (S12): the admin closes the confirmed week. Unticked tasks count as missed (UC3 A2); the
    screen warns about them before calling this. 409 WEEK_NOT_CONFIRMED / WEEK_CLOSED."""
    require_confirmed(week)
    move_to(week, WeekStatus.closed)
    await session.commit()
    return week


def _pct(part: float, whole: float) -> float | None:
    return round(100 * part / whole, 1) if whole else None


async def results(session: AsyncSession, week: Week) -> dict:
    """US25 / S13: per member completion %, minutes planned vs done, and drift from the agreed split; the
    missed tasks; the overloaded mark. Also readable while the week is still running (so far)."""
    if week.status == WeekStatus.draft:
        raise RuleViolation("WEEK_NOT_CONFIRMED")
    members = (await session.scalars(select(WeekMember).where(WeekMember.week_id == week.id))).all()
    names = {u.id: u.display_name for u in (await session.scalars(
        select(User).where(User.id.in_([m.user_id for m in members])))).all()}
    rows = (await session.execute(
        select(Assignment, Task).join(Task, Assignment.task_id == Task.id).where(Task.week_id == week.id)
        .order_by(Assignment.weekday, Task.name))).all()

    done_total = sum(t.duration_min for a, t in rows if a.done)
    by_member = []
    for m in sorted(members, key=lambda m: names.get(m.user_id, "")):
        mine = [(a, t) for a, t in rows if a.user_id == m.user_id]
        done = [(a, t) for a, t in mine if a.done]
        done_min = sum(t.duration_min for _, t in done)
        done_pct = _pct(done_min, done_total)       # their share of all the minutes done (drift, CA2 2.3.5)
        drift = round(done_pct - m.share_pct, 1) if done_pct is not None else None
        by_member.append({
            "user_id": m.user_id, "display_name": names.get(m.user_id, "?"), "share_pct": m.share_pct,
            "tasks_planned": len(mine), "tasks_done": len(done),
            "completion_pct": _pct(len(done), len(mine)),
            "planned_min": sum(t.duration_min for _, t in mine), "done_min": done_min,
            "done_pct": done_pct, "drift_pct": drift,
            "within_tolerance": drift is not None and abs(drift) <= week.tolerance_pct,
        })
    missed = [{
        "assignment_id": a.id, "task_name": t.name, "duration_min": t.duration_min, "weekday": a.weekday,
        "user_id": a.user_id, "display_name": names.get(a.user_id, "?"),
    } for a, t in rows if not a.done]
    plan = await planning.plan_view(session, week)
    return {
        "week_id": week.id,
        "status": week.status,
        "tolerance_pct": week.tolerance_pct,
        "overloaded": plan["overloaded"],
        "tasks_planned": len(rows),
        "tasks_done": sum(1 for a, _ in rows if a.done),
        "completion_pct": _pct(sum(1 for a, _ in rows if a.done), len(rows)),
        "planned_min": sum(t.duration_min for _, t in rows),
        "done_min": done_total,
        "members": by_member,
        "missed": missed,
    }
