"""Everything about a week the services need, read once: its members with names, their availability, its tasks,
and the solver input built from them. Used by the setup status (S2), planning (UC1) and the results (US25)."""
from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.days import DAYS, days_in_mask
from app.models import Availability, Frequency, Task, User, Week, WeekMember
from app.solver import MemberInput, Occurrence, PlanInput


class WeekData:
    """`members` are sorted by name. `free` has 7 values per member who saved any (0 for days not saved);
    `availability_set` holds the members who saved all 7 days of this week (decision 3).
    `occurrence_of` maps a saved assignment (task, day) back to its occurrence in `plan_input`.
    Days before `week.first_day` (a week started while under way) get no occurrences."""

    def __init__(self, week: Week, members: list[WeekMember], names: dict, free: dict, availability_set: set,
                 tasks: list[Task]):
        self.week, self.members, self.names, self.free = week, members, names, free
        self.availability_set = availability_set
        self.availability_missing = [self.name(m.user_id) for m in members if m.user_id not in availability_set]
        self.tasks = {t.id: t for t in tasks}
        occurrences, self.occurrence_of = [], {}
        first = week.first_day or 0
        for t in tasks:
            days = [d for d in days_in_mask(t.days_mask) if d >= first]   # a week started mid-week: not the past
            if not days:                            # a task only on days already past: nothing to plan
                continue
            if t.frequency == Frequency.each_day:   # one occurrence per allowed day
                for d in days:
                    self.occurrence_of[t.id, d] = len(occurrences)
                    occurrences.append(Occurrence(t.id, t.duration_min, [d], t.pinned_user_id))
            else:                                   # once: one occurrence, the solver picks the day
                for d in days:
                    self.occurrence_of[t.id, d] = len(occurrences)
                occurrences.append(Occurrence(t.id, t.duration_min, days, t.pinned_user_id))
        self.plan_input = PlanInput(
            members=[MemberInput(m.user_id, m.share_pct, self.free_of(m.user_id), m.adjustment_min) for m in members],
            occurrences=occurrences, tolerance_pct=week.tolerance_pct)

    def name(self, user_id) -> str:
        return self.names.get(user_id, "?")

    def free_of(self, user_id) -> list[int]:
        return self.free.get(user_id, [0] * DAYS)


async def load_week_data(session: AsyncSession, week: Week) -> WeekData:
    members = list((await session.scalars(select(WeekMember).where(WeekMember.week_id == week.id))).all())
    names = {u.id: u.display_name for u in (await session.scalars(
        select(User).where(User.id.in_([m.user_id for m in members])))).all()}
    members.sort(key=lambda m: names.get(m.user_id, ""))
    free = defaultdict(lambda: [0] * DAYS)
    counted = defaultdict(int)
    for a in (await session.scalars(select(Availability).where(Availability.week_id == week.id))).all():
        free[a.user_id][a.weekday] = a.free_min
        counted[a.user_id] += 1
    availability_set = {user_id for user_id, n in counted.items() if n == DAYS}
    tasks = list((await session.scalars(select(Task).where(Task.week_id == week.id).order_by(Task.id))).all())
    return WeekData(week, members, names, dict(free), availability_set, tasks)
