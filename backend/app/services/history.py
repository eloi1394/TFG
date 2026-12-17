"""Past weeks (US26, UI block U7): every closed week with its results summary, newest first, and the light
progress shown on the results page and the dashboard (weeks in a row, weeks mostly done). Calculated from the
weeks already stored, never saved (CA2 section 2.3.5: results are calculated, not stored)."""
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Week, WeekStatus
from app.schemas import HistoryMember, HistoryWeek, Streaks, WeekHistory
from app.services import running

MOSTLY_DONE_PCT = 80


def streaks(weeks: list[tuple[date, float | None]]) -> Streaks:
    """`weeks`: (start date, completion %) of the closed weeks, newest first.
    - weeks_in_a_row: from the newest, how many follow each other with no week missing (7 days apart)
    - weeks_mostly_done: from the newest, how many in a row had MOSTLY_DONE_PCT % or more of the tasks done"""
    in_a_row = 0
    for i, (start, _) in enumerate(weeks):
        if i and weeks[i - 1][0] - start != timedelta(days=7):
            break
        in_a_row += 1
    mostly_done = 0
    for _, completion in weeks:
        if completion is None or completion < MOSTLY_DONE_PCT:
            break
        mostly_done += 1
    return Streaks(weeks_in_a_row=in_a_row, weeks_mostly_done=mostly_done, mostly_done_pct=MOSTLY_DONE_PCT)


async def history(session: AsyncSession, household_id: int) -> WeekHistory:
    closed = (await session.scalars(
        select(Week).where(Week.household_id == household_id, Week.status == WeekStatus.closed)
        .order_by(Week.start_date.desc()))).all()
    weeks = []
    for week in closed:
        r = await running.results(session, week)
        nothing_done = all(m.drift_pct is None for m in r.members)
        weeks.append(HistoryWeek(
            week_id=week.id, start_date=week.start_date, overloaded=r.overloaded,
            tasks_planned=r.tasks_planned, tasks_done=r.tasks_done, completion_pct=r.completion_pct,
            split_held=None if nothing_done else all(m.within_tolerance for m in r.members if m.drift_pct is not None),
            members=[HistoryMember(user_id=m.user_id, display_name=m.display_name, completion_pct=m.completion_pct,
                                   drift_pct=m.drift_pct, within_tolerance=m.within_tolerance) for m in r.members],
        ))
    return WeekHistory(weeks=weeks, streaks=streaks([(w.start_date, w.completion_pct) for w in weeks]))
