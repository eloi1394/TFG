"""PlanningService (CA2 Figure 5, UC1): connects the standalone solver to the database.

generate(): week from the database → PlanInput → solver (in a worker thread) → assignments saved on the week →
a plan view with names. plan_view(): the saved plan, its figures recalculated (results are calculated, not
stored: CA2 section 2.3.5). The solver never sees the database, only plain data (section 2.4.3).
"""
from collections import defaultdict
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.config import SOLVER_WORKERS
from app.errors import RuleViolation
from app.models import (Assignment, Availability, Frequency, SolverStatus, Task, User, Week, WeekMember,
                        WeekStatus)
from app.solver import (AllocationSolver, MemberInput, Occurrence, PlanInput, PlanResult, Problem, SolveStatus,
                        split_band, summarize)
from app.solver import Assignment as PlannedAssignment
from app.services.weeks import days_in_mask, discard_plan, move_to, require_draft

SOLVER = AllocationSolver(num_workers=SOLVER_WORKERS)

DAY_SHORT = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
DAY_LONG = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
TO_DB_STATUS = {SolveStatus.OPTIMAL: SolverStatus.optimal, SolveStatus.FEASIBLE: SolverStatus.feasible}
FROM_DB_STATUS = {v: k for k, v in TO_DB_STATUS.items()}


class WeekData:
    """Everything about a week the planner needs, read once: members with names, availability, tasks, and the
    solver input built from them. `occurrence_of` maps a saved assignment (task, day) back to its occurrence."""

    def __init__(self, week: Week, members: list[WeekMember], names: dict, free: dict, tasks: list[Task],
                 availability_missing: list[str]):
        self.week, self.members, self.names, self.free = week, members, names, free
        self.availability_missing = availability_missing  # names of members who haven't saved their free time
        self.tasks = {t.id: t for t in tasks}
        occurrences, self.occurrence_of = [], {}
        for t in tasks:
            days = days_in_mask(t.days_mask)
            if t.frequency == Frequency.each_day:   # one occurrence per allowed day
                for d in days:
                    self.occurrence_of[t.id, d] = len(occurrences)
                    occurrences.append(Occurrence(t.id, t.duration_min, [d], t.pinned_user_id))
            else:                                   # once: one occurrence, the solver picks the day
                for d in days:
                    self.occurrence_of[t.id, d] = len(occurrences)
                occurrences.append(Occurrence(t.id, t.duration_min, days, t.pinned_user_id))
        self.plan_input = PlanInput(
            members=[MemberInput(m.user_id, m.share_pct, free.get(m.user_id, [0] * 7), m.adjustment_min)
                     for m in members],
            occurrences=occurrences, tolerance_pct=week.tolerance_pct)


async def load_week_data(session: AsyncSession, week: Week) -> WeekData:
    members = list((await session.scalars(select(WeekMember).where(WeekMember.week_id == week.id))).all())
    names = {u.id: u.display_name for u in (await session.scalars(
        select(User).where(User.id.in_([m.user_id for m in members])))).all()}
    members.sort(key=lambda m: names.get(m.user_id, ""))
    free = defaultdict(lambda: [0] * 7)
    rows = (await session.scalars(select(Availability).where(Availability.week_id == week.id))).all()
    counted = defaultdict(int)
    for a in rows:
        free[a.user_id][a.weekday] = a.free_min
        counted[a.user_id] += 1
    tasks = list((await session.scalars(select(Task).where(Task.week_id == week.id).order_by(Task.id))).all())
    missing = [names.get(m.user_id, "?") for m in members if counted[m.user_id] != 7]
    return WeekData(week, members, names, dict(free), tasks, missing)


async def generate(session: AsyncSession, week: Week) -> dict:
    """UC1 steps 2-3: run the solver on the draft week and save the plan, replacing any earlier one.
    Blocked until every member has set their free time (decision 3) and the week has tasks."""
    require_draft(week)
    data = await load_week_data(session, week)
    if data.availability_missing:
        raise RuleViolation("AVAILABILITY_MISSING")
    if not data.tasks:
        raise RuleViolation("NO_TASKS")
    if sum(m.share_pct for m in data.members) != 100:
        raise RuleViolation("SHARES_MUST_ADD_UP_TO_100")

    result = await run_in_threadpool(SOLVER.solve, data.plan_input)  # up to 10 s: don't block the server

    await discard_plan(session, week)
    occurrences = data.plan_input.occurrences
    if result.has_plan:
        session.add_all(Assignment(task_id=occurrences[a.occurrence].task_id, user_id=a.member_id, weekday=a.day)
                        for a in result.assignments)
        week.solver_status = TO_DB_STATUS[result.status]
        week.plan_generated_at = datetime.now(UTC)
    week.solve_ms = result.solve_ms  # kept for the evaluation (O2), also when no plan was found
    await session.commit()
    if result.has_plan:
        return await plan_view(session, week)  # as saved, with the assignment ids (ticking, block 6)
    return view(data, result)


async def plan_view(session: AsyncSession, week: Week) -> dict:
    """The saved plan of a week, for every member (decision 2), or an empty view if none is saved."""
    data = await load_week_data(session, week)
    if week.solver_status is None:
        return view(data, None)
    task_ids = list(data.tasks)
    saved = (await session.scalars(select(Assignment).where(Assignment.task_id.in_(task_ids)))).all()
    # every saved assignment matches an occurrence: edits after generating discard the plan (decision 5)
    planned = [PlannedAssignment(data.occurrence_of[a.task_id, a.weekday], a.user_id, a.weekday)
               for a in saved if (a.task_id, a.weekday) in data.occurrence_of]
    result = summarize(data.plan_input, planned, FROM_DB_STATUS[week.solver_status], week.solve_ms or 0)
    return view(data, result, saved={(a.task_id, a.weekday): a for a in saved})


async def confirm(session: AsyncSession, week: Week, accept_overload: bool) -> Week:
    """UC1 step 5 / US18: the admin confirms the generated plan; the week moves to confirmed and its members,
    shares and plan are frozen (only ticking changes it from now on). 409 NO_PLAN_TO_CONFIRM if no plan is
    saved; an overloaded plan needs accept_overload ("Confirm anyway", decision 4), else 409 OVERLOAD_NOT_ACCEPTED."""
    require_draft(week)
    if week.solver_status is None:
        raise RuleViolation("NO_PLAN_TO_CONFIRM")
    plan = await plan_view(session, week)
    if plan["overloaded"] and not accept_overload:
        raise RuleViolation("OVERLOAD_NOT_ACCEPTED")
    move_to(week, WeekStatus.confirmed)
    await session.commit()
    return week


# --- the response: names instead of ids ---

def problem_message(data: WeekData, problem: Problem) -> str:
    """"Weekly shop (Sat, pinned to Sam): Sam is unavailable on Saturday" (CA2 section 2.5.2)."""
    task = data.tasks.get(problem.task_id)
    if task is None:
        return problem.reason
    short = "/".join(DAY_SHORT[d] for d in problem.days)
    long = " or ".join(DAY_LONG[d] for d in problem.days)
    if problem.pinned_to is not None:
        who = data.names.get(problem.pinned_to, "?")
        return f"{task.name} ({short}, pinned to {who}): {who} is unavailable on {long}"
    return f"{task.name} ({short}): nobody is available on {long}"


def view(data: WeekData, result: PlanResult | None, saved: dict | None = None) -> dict:
    """`saved`: the saved assignment rows by (task, day), for their id and tick; empty for an unsaved result."""
    week, plan_input = data.week, data.plan_input
    total = sum(o.duration_min for o in plan_input.occurrences)
    members = []
    for m, member_input in zip(data.members, plan_input.members):
        lo, hi = split_band(member_input, plan_input.tolerance_pct, total)
        minutes = result.minutes.get(m.user_id, 0) if result else 0
        overload = dict(result.overload_min.get(m.user_id, {})) if result else {}
        members.append({
            "user_id": m.user_id, "display_name": data.names.get(m.user_id, "?"), "share_pct": m.share_pct,
            "band_min": lo, "band_max": hi, "minutes": minutes,
            "pct": round(100 * minutes / total, 1) if total else 0.0,
            "free_min": list(member_input.free_min),
            "overload_min": sum(overload.values()), "overload_by_day": overload,
            "band_deviation_min": result.band_deviation_min.get(m.user_id, 0) if result else 0,
        })
    assignments = []
    if result and result.has_plan:
        for a in result.assignments:
            task = data.tasks[plan_input.occurrences[a.occurrence].task_id]
            row = (saved or {}).get((task.id, a.day))
            assignments.append({
                "id": row.id if row else None,
                "task_id": task.id, "task_name": task.name, "duration_min": task.duration_min,
                "user_id": a.member_id, "display_name": data.names.get(a.member_id, "?"), "weekday": a.day,
                "done": bool(row and row.done), "done_at": row.done_at if row else None,
            })
        assignments.sort(key=lambda a: (a["weekday"], a["display_name"], a["task_name"]))
    problems = [{
        "task_id": p.task_id, "task_name": data.tasks[p.task_id].name if p.task_id in data.tasks else None,
        "days": list(p.days), "pinned_user_id": p.pinned_to, "message": problem_message(data, p),
    } for p in (result.problems if result else ())]
    return {
        "week_id": week.id,
        "status": result.status.value if result else None,
        "generated_at": week.plan_generated_at,
        "solve_ms": result.solve_ms if result else None,
        "overloaded": bool(result and result.has_plan and result.overloaded),
        "total_min": total,
        "tolerance_pct": plan_input.tolerance_pct,
        "members": members,
        "assignments": assignments,
        "problems": problems,
    }
