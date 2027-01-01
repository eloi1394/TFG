"""PlanningService (CA2 Figure 5, UC1): connects the standalone solver to the database.

generate(): week from the database → PlanInput → solver (in a worker thread) → assignments saved on the week →
a plan view with names. plan_view(): the saved plan, its figures recalculated (results are calculated, not
stored: CA2 section 2.3.5). The solver never sees the database, only plain data (section 2.4.3).
"""
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.config import SOLVER_WORKERS
from app.days import DAY_LONG, DAY_SHORT
from app.errors import RuleViolation
from app.models import Assignment, SolverStatus, Week, WeekStatus
from app.schemas import PlanAssignment, PlanMember, PlanProblem, PlanRead
from app.services.week_data import WeekData, load_week_data
from app.services.weeks import clear_plan, move_to, require_draft
from app.solver import AllocationSolver, PlanResult, Problem, SolveStatus, split_band, summarize
from app.solver import Assignment as PlannedAssignment

SOLVER = AllocationSolver(num_workers=SOLVER_WORKERS)

TO_DB_STATUS = {SolveStatus.OPTIMAL: SolverStatus.optimal, SolveStatus.FEASIBLE: SolverStatus.feasible}
FROM_DB_STATUS = {v: k for k, v in TO_DB_STATUS.items()}


async def generate(session: AsyncSession, week: Week) -> PlanRead:
    """UC1 steps 2-3: run the solver on the draft week and save the plan, replacing any earlier one.
    Blocked until every member has set their free time (decision 3) and the week has tasks."""
    require_draft(week)
    data = await load_week_data(session, week)
    made_from = week.revision  # R1: the data the solver sees
    if data.availability_missing:
        raise RuleViolation("AVAILABILITY_MISSING")
    if not data.tasks:
        raise RuleViolation("NO_TASKS")

    result = await run_in_threadpool(SOLVER.solve, data.plan_input)  # up to 10 s: don't block the server

    # R1: save it only if nothing changed while the solver ran (free time, tasks, split, another plan, confirmed).
    # Compare-and-set in one statement: the first write takes SQLite's write lock until the commit.
    moved = await session.execute(update(Week).where(Week.id == week.id, Week.revision == made_from,
                                                     Week.status == WeekStatus.draft)
                                  .values(revision=made_from + 1))
    if moved.rowcount == 0:
        await session.rollback()
        raise RuleViolation("WEEK_CHANGED")
    week.revision = made_from + 1
    await clear_plan(session, week)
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


async def saved_plan(session: AsyncSession, data: WeekData) -> tuple[list[Assignment], PlanResult | None]:
    """The week's saved assignment rows, and the plan they make with its figures recalculated.
    ([], None) if no plan is saved."""
    week = data.week
    if week.solver_status is None:
        return [], None
    saved = list((await session.scalars(select(Assignment).where(Assignment.task_id.in_(list(data.tasks))))).all())
    # every saved assignment matches an occurrence: edits after generating discard the plan (decision 5)
    planned = [PlannedAssignment(data.occurrence_of[a.task_id, a.weekday], a.user_id, a.weekday)
               for a in saved if (a.task_id, a.weekday) in data.occurrence_of]
    return saved, summarize(data.plan_input, planned, FROM_DB_STATUS[week.solver_status], week.solve_ms or 0)


async def plan_view(session: AsyncSession, week: Week) -> PlanRead:
    """The saved plan of a week, for every member (decision 2), or an empty view if none is saved."""
    data = await load_week_data(session, week)
    saved, result = await saved_plan(session, data)
    return view(data, result, saved={(a.task_id, a.weekday): a for a in saved})


async def confirm(session: AsyncSession, week: Week, accept_overload: bool, revision: int | None = None) -> Week:
    """UC1 step 5 / US18: the admin confirms the generated plan; the week moves to confirmed and its members,
    shares and plan are frozen (only ticking changes it from now on). 409 NO_PLAN_TO_CONFIRM if no plan is
    saved; an overloaded plan needs accept_overload ("Confirm anyway", decision 4), else 409 OVERLOAD_NOT_ACCEPTED.
    R1: `revision` is the plan the admin saw; 409 PLAN_CHANGED if the week moved on since (a new plan, an edit)."""
    require_draft(week)
    # takes the write lock first, so no edit or new plan can slip in between this check and the commit
    expected = week.revision if revision is None else revision
    locked = await session.execute(update(Week).where(Week.id == week.id, Week.revision == expected,
                                                      Week.status == WeekStatus.draft).values(revision=expected))
    if locked.rowcount == 0:
        await session.rollback()
        raise RuleViolation("PLAN_CHANGED")
    if week.solver_status is None:
        raise RuleViolation("NO_PLAN_TO_CONFIRM")
    _, result = await saved_plan(session, await load_week_data(session, week))
    if result.overloaded and not accept_overload:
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
        who = data.name(problem.pinned_to)
        return f"{task.name} ({short}, pinned to {who}): {who} is unavailable on {long}"
    return f"{task.name} ({short}): nobody is available on {long}"


def view(data: WeekData, result: PlanResult | None, saved: dict | None = None) -> PlanRead:
    """`saved`: the saved assignment rows by (task, day), for their id and tick; empty for an unsaved result."""
    week, plan_input = data.week, data.plan_input
    total = sum(o.duration_min for o in plan_input.occurrences)
    members = []
    for m, member_input in zip(data.members, plan_input.members):
        lo, hi = split_band(member_input, plan_input.tolerance_pct, total)
        minutes = result.minutes.get(m.user_id, 0) if result else 0
        overload = dict(result.overload_min.get(m.user_id, {})) if result else {}
        members.append(PlanMember(
            user_id=m.user_id, display_name=data.name(m.user_id), share_pct=m.share_pct,
            band_min=lo, band_max=hi, minutes=minutes,
            pct=round(100 * minutes / total, 1) if total else 0.0,
            free_min=list(member_input.free_min),
            overload_min=sum(overload.values()), overload_by_day=overload,
            band_deviation_min=result.band_deviation_min.get(m.user_id, 0) if result else 0,
        ))
    assignments = []
    if result and result.has_plan:
        for a in result.assignments:
            task = data.tasks[plan_input.occurrences[a.occurrence].task_id]
            row = (saved or {}).get((task.id, a.day))
            assignments.append(PlanAssignment(
                id=row.id if row else None,
                task_id=task.id, task_name=task.name, duration_min=task.duration_min,
                user_id=a.member_id, display_name=data.name(a.member_id), weekday=a.day,
                done=bool(row and row.done), done_at=row.done_at if row else None,
            ))
        assignments.sort(key=lambda a: (a.weekday, a.display_name, a.task_name))
    problems = [PlanProblem(
        task_id=p.task_id, task_name=data.tasks[p.task_id].name if p.task_id in data.tasks else None,
        days=list(p.days), pinned_user_id=p.pinned_to, message=problem_message(data, p),
    ) for p in (result.problems if result else ())]
    return PlanRead(
        week_id=week.id,
        revision=week.revision,
        status=result.status.value if result else None,
        generated_at=week.plan_generated_at,
        solve_ms=result.solve_ms if result else None,
        overloaded=bool(result and result.has_plan and result.overloaded),
        total_min=total,
        tolerance_pct=plan_input.tolerance_pct,
        members=members,
        assignments=assignments,
        problems=problems,
    )
