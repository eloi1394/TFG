"""Week endpoints: list and start weeks, a week's setup status, each member's availability, and the plan:
generate, read and confirm it (blocks 0, 2-5)."""
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_async_session
from app.deps import current_membership, require_admin
from app.models import Membership
from app.schemas import (AvailabilityRead, AvailabilityUpdate, PlanRead, WeekConfirm, WeekRead, WeekSetupRead,
                         WeekStart)
from app.services import availability, planning, tasks
from app.services import weeks as service

router = APIRouter(prefix="/weeks", tags=["weeks"])


@router.get("", response_model=list[WeekRead])
async def list_weeks(session: AsyncSession = Depends(get_async_session), me: Membership = Depends(current_membership)):
    """The household's weeks, newest first (S1 uses it to offer repeating last week; history later)."""
    return await service.list_weeks(session, me.household_id)


@router.post("", response_model=WeekRead, status_code=status.HTTP_201_CREATED)
async def start_week(body: WeekStart | None = None, session: AsyncSession = Depends(get_async_session),
                     me: Membership = Depends(require_admin)):
    """Admins only (S1). Starts a draft week on the coming Monday, optionally with last week's tasks (US10).
    409 WEEK_ALREADY_OPEN."""
    week = await service.start_week(session, me.household)
    if body is not None and body.copy_last_week_tasks:
        await tasks.copy_tasks_from_previous_week(session, week)
        await session.commit()
    return week


@router.get("/current", response_model=WeekRead | None)
async def read_current_week(session: AsyncSession = Depends(get_async_session),
                            me: Membership = Depends(current_membership)):
    """The household's open week (draft or confirmed), or null if none has been started."""
    return await service.get_open_week(session, me.household_id)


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
    """UC1 step 5 (S6 → S9). Admins only. 409 NO_PLAN_TO_CONFIRM / OVERLOAD_NOT_ACCEPTED / WEEK_NOT_DRAFT.
    After this the week's tasks, split, members and availability are frozen; only ticking changes it."""
    week = await service.get_household_week(session, me.household_id, week_id)
    return await planning.confirm(session, week, body.accept_overload if body else False)
