"""Each member's free minutes per day of a week (US6, S3).

Stored per week (decision 1), so past weeks keep the free time they were planned with. A member's form is
prefilled from their last week, but it only counts as *set* once they save it for this week: the plan can't be
generated until every member has (decision 3).
"""
import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.days import DAYS
from app.errors import Forbidden
from app.models import Availability, User, Week, WeekMember
from app.schemas import AvailabilityRead, MemberAvailability
from app.services.weeks import discard_plan, require_draft


async def _saved(session: AsyncSession, week_id: int, user_id: uuid.UUID) -> list[int] | None:
    rows = (await session.scalars(select(Availability)
                                  .where(Availability.week_id == week_id, Availability.user_id == user_id)
                                  .order_by(Availability.weekday))).all()
    return [r.free_min for r in rows] if len(rows) == DAYS else None


async def get_my_availability(session: AsyncSession, week: Week, user_id: uuid.UUID) -> AvailabilityRead:
    """This week's free minutes if saved; otherwise the member's most recent earlier week, as a suggestion."""
    saved = await _saved(session, week.id, user_id)
    if saved is not None:
        return AvailabilityRead(free_min=saved, saved=True, prefilled_from=None)
    earlier = (await session.scalars(
        select(Week).join(Availability, Availability.week_id == Week.id)
        .where(Week.household_id == week.household_id, Week.start_date < week.start_date,
               Availability.user_id == user_id)
        .order_by(Week.start_date.desc()).limit(1))).first()
    if earlier is not None:
        return AvailabilityRead(free_min=await _saved(session, earlier.id, user_id), saved=False,
                                prefilled_from=earlier.start_date)
    return AvailabilityRead(free_min=[0] * DAYS, saved=False, prefilled_from=None)


async def set_my_availability(session: AsyncSession, week: Week, user_id: uuid.UUID, free_min: list[int]) -> None:
    """Save the member's own 7 values (0 = unavailable that day). Draft weeks only."""
    require_draft(week)
    if await session.get(WeekMember, (week.id, user_id)) is None:
        raise Forbidden("NOT_IN_THIS_WEEK")
    await discard_plan(session, week)
    await session.execute(delete(Availability).where(Availability.week_id == week.id, Availability.user_id == user_id))
    session.add_all(Availability(week_id=week.id, user_id=user_id, weekday=d, free_min=m) for d, m in enumerate(free_min))
    await session.commit()


async def everyone_availability(session: AsyncSession, week: Week) -> list[MemberAvailability]:
    """Every member of the week with their saved free time (U5: the week's table). Anyone in the household reads
    it; each member still changes only their own (decision: each member enters their own free time)."""
    members = (await session.execute(
        select(WeekMember.user_id, User.display_name).join(User, User.id == WeekMember.user_id)
        .where(WeekMember.week_id == week.id).order_by(WeekMember.created_at, User.display_name))).all()
    return [MemberAvailability(user_id=user_id, display_name=name, free_min=await _saved(session, week.id, user_id))
            for user_id, name in members]
