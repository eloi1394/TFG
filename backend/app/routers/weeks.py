"""Week endpoints: start a week, its setup status, and each member's availability (blocks 0 and 2)."""
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_async_session
from app.deps import current_membership, require_admin
from app.models import Membership
from app.schemas import AvailabilityRead, AvailabilityUpdate, WeekRead, WeekSetupRead
from app.services import availability
from app.services import weeks as service

router = APIRouter(prefix="/weeks", tags=["weeks"])


@router.post("", response_model=WeekRead, status_code=status.HTTP_201_CREATED)
async def start_week(session: AsyncSession = Depends(get_async_session), me: Membership = Depends(require_admin)):
    """Admins only (S1). Starts a draft week on the coming Monday. 409 WEEK_ALREADY_OPEN."""
    return await service.start_week(session, me.household)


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
