"""Week endpoints: list and start weeks, a week's setup status, each member's availability, and the plan:
generate, read and confirm it; ticking, closing and the results (blocks 0, 2-6)."""
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_async_session
from app.deps import current_membership, require_admin
from app.models import Membership
from app.schemas import (AvailabilityRead, AvailabilityUpdate, MemberAvailability, PlanRead, TickRead, TickUpdate,
                         WeekConfirm, WeekHistory, WeekRead, WeekResults, WeekSetupRead, WeekStart)
from app.services import availability, history, planning, running, tasks
from app.services import weeks as service

router = APIRouter(prefix="/weeks", tags=["weeks"])


@router.get("", response_model=list[WeekRead])
async def list_weeks(session: AsyncSession = Depends(get_async_session), me: Membership = Depends(current_membership)):
    """The household's weeks, newest first (S1 uses it to offer repeating last week). History: GET /weeks/history."""
    return await service.list_weeks(session, me.household_id)


@router.post("", response_model=WeekRead, status_code=status.HTTP_201_CREATED)
async def start_week(body: WeekStart | None = None, session: AsyncSession = Depends(get_async_session),
                     me: Membership = Depends(require_admin)):
    """Admins only (S1). Starts a draft week on the coming Monday (or the Monday after the last week), optionally
    with last week's tasks (US10); also while another week runs. 409 WEEK_ALREADY_OPEN if one is being prepared.
    this_week: the week under way instead (409 THIS_WEEK_TAKEN if there's already one)."""
    week = await service.start_week(session, me.household, this_week=bool(body and body.this_week))
    if body is not None and body.copy_last_week_tasks:
        await tasks.copy_tasks_from_previous_week(session, week)
        await session.commit()
    return week


@router.get("/current", response_model=WeekRead | None)
async def read_current_week(session: AsyncSession = Depends(get_async_session),
                            me: Membership = Depends(current_membership)):
    """The week in course: the earliest week not closed yet (draft or confirmed), or null if none is open.
    The full list, with the next week being prepared, is GET /weeks."""
    return await service.get_current_week(session, me.household_id)


@router.get("/history", response_model=WeekHistory)
async def read_history(session: AsyncSession = Depends(get_async_session),
                       me: Membership = Depends(current_membership)):
    """US26 (U7): every closed week with its results summary, newest first, and the streaks. Every member reads
    it. Declared before /{week_id}, so "history" isn't taken for a week id."""
    return await history.history(session, me.household_id)


@router.get("/{week_id}", response_model=WeekRead)
async def read_week(week_id: int, session: AsyncSession = Depends(get_async_session),
                    me: Membership = Depends(current_membership)):
    return await service.get_household_week(session, me.household_id, week_id)


@router.get("/{week_id}/setup", response_model=WeekSetupRead)
async def read_week_setup(week_id: int, session: AsyncSession = Depends(get_async_session),
                          me: Membership = Depends(current_membership)):
    """S2: who has set their free time, the split, the tasks, and whether the plan can be generated."""
    week = await service.get_household_week(session, me.household_id, week_id)
    return await service.week_setup(session, week)


@router.get("/{week_id}/availability", response_model=list[MemberAvailability])
async def read_everyone_availability(week_id: int, session: AsyncSession = Depends(get_async_session),
                                     me: Membership = Depends(current_membership)):
    """U5: everyone's saved free time of the week, for the Members & free time table. Any member reads it."""
    week = await service.get_household_week(session, me.household_id, week_id)
    return await availability.everyone_availability(session, week)


@router.get("/{week_id}/availability/me", response_model=AvailabilityRead)
async def read_my_availability(week_id: int, session: AsyncSession = Depends(get_async_session),
                               me: Membership = Depends(current_membership)):
    week = await service.get_household_week(session, me.household_id, week_id)
    return await availability.get_my_availability(session, week, me.user_id)


@router.put("/{week_id}/availability/me", response_model=AvailabilityRead)
async def save_my_availability(week_id: int, body: AvailabilityUpdate,
                               session: AsyncSession = Depends(get_async_session),
                               me: Membership = Depends(current_membership)):
    """Each member sets only their own (S3). Draft weeks only: 409 WEEK_NOT_DRAFT / WEEK_CLOSED."""
    user_id = me.user_id
    week = await service.get_household_week(session, me.household_id, week_id)
    await availability.set_my_availability(session, week, user_id, body.free_min)
    return await availability.get_my_availability(session, week, user_id)


@router.post("/{week_id}/plan", response_model=PlanRead)
async def generate_plan(week_id: int, session: AsyncSession = Depends(get_async_session),
                        me: Membership = Depends(require_admin)):
    """UC1: generate (or regenerate) the week's plan. Admins only (decision 6), draft weeks only.
    409 AVAILABILITY_MISSING / NO_TASKS. An impossible week is not an error: status "infeasible" + problems."""
    week = await service.get_household_week(session, me.household_id, week_id)
    return await planning.generate(session, week)


@router.get("/{week_id}/plan", response_model=PlanRead)
async def read_plan(week_id: int, session: AsyncSession = Depends(get_async_session),
                    me: Membership = Depends(current_membership)):
    """The saved plan, for every member, also before it's confirmed (decision 2)."""
    week = await service.get_household_week(session, me.household_id, week_id)
    return await planning.plan_view(session, week)


@router.post("/{week_id}/confirm", response_model=WeekRead)
async def confirm_plan(week_id: int, body: WeekConfirm | None = None,
                       session: AsyncSession = Depends(get_async_session), me: Membership = Depends(require_admin)):
    """UC1 step 5 (S6 → S9). Admins only. 409 NO_PLAN_TO_CONFIRM / OVERLOAD_NOT_ACCEPTED / WEEK_NOT_DRAFT /
    PLAN_CHANGED (R1: the plan shown is outdated).
    After this the week's tasks, split, members and availability are frozen; only ticking changes it."""
    week = await service.get_household_week(session, me.household_id, week_id)
    return await planning.confirm(session, week, body.accept_overload if body else False,
                                  body.revision if body else None)


@router.put("/{week_id}/assignments/{assignment_id}", response_model=TickRead)
async def tick_assignment(week_id: int, assignment_id: int, body: TickUpdate,
                          session: AsyncSession = Depends(get_async_session),
                          me: Membership = Depends(current_membership)):
    """US23 (S10): tick or untick one of my own tasks. 403 NOT_YOUR_TASK (UC3 A1), 404 ASSIGNMENT_NOT_FOUND,
    409 WEEK_NOT_CONFIRMED / WEEK_CLOSED."""
    week = await service.get_household_week(session, me.household_id, week_id)
    return await running.tick(session, week, assignment_id, me.user_id, body.done)


@router.post("/{week_id}/close", response_model=WeekRead)
async def close_week(week_id: int, session: AsyncSession = Depends(get_async_session),
                     me: Membership = Depends(require_admin)):
    """UC3 step 4 (S12). Admins only. Unticked tasks count as missed. 409 WEEK_NOT_CONFIRMED / WEEK_CLOSED."""
    week = await service.get_household_week(session, me.household_id, week_id)
    return await running.close(session, week)


@router.get("/{week_id}/results", response_model=WeekResults)
async def read_results(week_id: int, session: AsyncSession = Depends(get_async_session),
                       me: Membership = Depends(current_membership)):
    """US25 (S13): calculated, not stored. Confirmed (so far) or closed weeks; 409 WEEK_NOT_CONFIRMED for a draft."""
    week = await service.get_household_week(session, me.household_id, week_id)
    return await running.results(session, week)
