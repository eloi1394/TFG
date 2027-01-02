"""Week lookup and the week status rules (section 2.3.4).

A week moves draft → confirmed → closed, never back:
- only a **draft** week can be edited (tasks, shares, availability, generating the plan)
- a **confirmed** week only changes through ticking
- a **closed** week never changes
Every endpoint that changes a week calls one of the require_* guards first, so the rule lives in one place.

A week is a snapshot of the household (CA2 section 2.3.1): its members, shares and tolerance are stored on the
week. **While the week is a draft they follow the household** (a member who joins, or a split saved on the
household page, reaches the draft week too); **once the plan is confirmed they're frozen**, so past weeks keep
the split they were planned and done with.
"""
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.days import task_minutes
from app.errors import NotFound, RuleViolation
from app.models import Assignment, Household, Membership, Task, Week, WeekMember, WeekStatus
from app.schemas import WeekMemberSetup, WeekRead, WeekSetupRead
from app.services.week_data import load_week_data

TRANSITIONS: dict[WeekStatus, set[WeekStatus]] = {
    WeekStatus.draft: {WeekStatus.confirmed},
    WeekStatus.confirmed: {WeekStatus.closed},
    WeekStatus.closed: set(),
}


async def get_current_week(session: AsyncSession, household_id: int) -> Week | None:
    """The week in course: the household's earliest week that isn't closed, or None. Usually the confirmed week
    being ticked; the draft only when nothing runs. Since U2 the next week can be prepared, and even
    confirmed, while this one runs, so several weeks can be open."""
    return await session.scalar(
        select(Week).where(Week.household_id == household_id, Week.status != WeekStatus.closed)
        .order_by(Week.start_date).limit(1))


async def get_draft_week(session: AsyncSession, household_id: int) -> Week | None:
    """The week being prepared (the database allows at most one per household), or None."""
    return await session.scalar(
        select(Week).where(Week.household_id == household_id, Week.status == WeekStatus.draft))


async def list_weeks(session: AsyncSession, household_id: int) -> list[Week]:
    return list((await session.scalars(
        select(Week).where(Week.household_id == household_id).order_by(Week.start_date.desc()))).all())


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


async def discard_plan(session: AsyncSession, week: Week) -> None:
    """Decision 5: a generated plan only matches the tasks, availability and split it was made from, so any
    change to them in a draft week deletes it; the admin generates again. The caller commits.
    R1: also moves the week's revision on, in the database (not from this request's copy, which may be old), so a
    plan being generated meanwhile isn't saved. 409 WEEK_NOT_DRAFT if the week was confirmed meanwhile."""
    if week.status != WeekStatus.draft:
        return
    moved = await session.execute(update(Week).where(Week.id == week.id, Week.status == WeekStatus.draft)
                                  .values(revision=Week.revision + 1))
    if moved.rowcount == 0:
        raise RuleViolation("WEEK_NOT_DRAFT")
    await session.refresh(week, ["revision"])
    await clear_plan(session, week)


async def clear_plan(session: AsyncSession, week: Week) -> None:
    """Delete the week's saved plan (its assignments and figures), without touching the revision."""
    task_ids = select(Task.id).where(Task.week_id == week.id)
    await session.execute(delete(Assignment).where(Assignment.task_id.in_(task_ids)))
    week.plan_generated_at = None
    week.solver_status = None
    week.solve_ms = None


# --- starting a week (S1) ---

def coming_monday(today: date) -> date:
    """Today if it's Monday, otherwise the next Monday."""
    return today + timedelta(days=(7 - today.weekday()) % 7)


async def start_week(session: AsyncSession, household: Household, today: date | None = None,
                     this_week: bool = False) -> Week:
    """Start the household's next week as a draft, with the household's members, shares and tolerance.
    It starts on the coming Monday, or the Monday after the last week if that one is later, so the next week
    can be started while the current one runs. 409 WEEK_ALREADY_OPEN if a week is already being prepared (also
    caught by the database if two admins start one at the same moment).
    this_week (audit B1): the week under way instead. It keeps its Monday as the start date, but nothing is
    planned before today (first_day, polish A4); 409 THIS_WEEK_TAKEN if the household already has a week there."""
    if await get_draft_week(session, household.id):
        raise RuleViolation("WEEK_ALREADY_OPEN")
    today = today or date.today()
    last_start = await session.scalar(select(func.max(Week.start_date)).where(Week.household_id == household.id))
    if this_week:
        start = today - timedelta(days=today.weekday())
        if last_start is not None and last_start >= start:
            raise RuleViolation("THIS_WEEK_TAKEN")
    else:
        start = coming_monday(today)
        if last_start is not None and start <= last_start:
            start = last_start + timedelta(days=7)
    week = Week(household_id=household.id, start_date=start, status=WeekStatus.draft,
                tolerance_pct=household.tolerance_pct, first_day=today.weekday() if this_week else 0)
    session.add(week)
    try:
        await session.flush()
        for m in household.memberships:
            session.add(WeekMember(week_id=week.id, user_id=m.user_id, share_pct=m.share_pct))
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise RuleViolation("WEEK_ALREADY_OPEN") from None
    return week


async def sync_draft_week(session: AsyncSession, household_id: int) -> None:
    """Make the open draft week follow the household: add members who joined, copy shares and tolerance.
    Does nothing if there is no draft week. The caller commits."""
    week = await get_draft_week(session, household_id)
    if week is None:
        return
    household = await session.get(Household, household_id)
    memberships = (await session.scalars(select(Membership).where(Membership.household_id == household_id))).all()
    in_week = {wm.user_id: wm for wm in
               (await session.scalars(select(WeekMember).where(WeekMember.week_id == week.id))).all()}
    await discard_plan(session, week)  # the split or the members changed
    week.tolerance_pct = household.tolerance_pct
    for m in memberships:
        if m.user_id in in_week:
            in_week[m.user_id].share_pct = m.share_pct
        else:
            session.add(WeekMember(week_id=week.id, user_id=m.user_id, share_pct=m.share_pct))


# --- week setup status (S2) ---

async def week_setup(session: AsyncSession, week: Week) -> WeekSetupRead:
    """What the week still needs before the plan can be generated (decision 3: everyone's availability)."""
    data = await load_week_data(session, week)
    members = [WeekMemberSetup(user_id=m.user_id, display_name=data.name(m.user_id), share_pct=m.share_pct,
                               availability_set=m.user_id in data.availability_set,
                               free_min=sum(data.free_of(m.user_id)))
               for m in data.members]
    task_min = sum(task_minutes(t) for t in data.tasks.values())
    free_min = sum(m.free_min for m in members)
    return WeekSetupRead(
        week=WeekRead.model_validate(week),
        tolerance_pct=week.tolerance_pct,
        members=members,
        missing_availability=data.availability_missing,
        task_count=len(data.tasks),
        task_min=task_min,
        free_min=free_min,
        likely_overloaded=task_min > free_min,
        ready_to_generate=week.status == WeekStatus.draft and not data.availability_missing and bool(data.tasks),
    )
