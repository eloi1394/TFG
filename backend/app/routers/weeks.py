"""Week endpoints. Read-only for now: starting and editing weeks comes in later blocks (CA3 coding plan)."""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_async_session
from app.deps import current_membership
from app.models import Membership
from app.schemas import WeekRead
from app.services import weeks as service

router = APIRouter(prefix="/weeks", tags=["weeks"])


@router.get("/current", response_model=WeekRead | None)
async def read_current_week(session: AsyncSession = Depends(get_async_session),
                            me: Membership = Depends(current_membership)):
    """The household's open week (draft or confirmed), or null if none has been started."""
    return await service.get_open_week(session, me.household_id)


@router.get("/{week_id}", response_model=WeekRead)
async def read_week(week_id: int, session: AsyncSession = Depends(get_async_session),
                    me: Membership = Depends(current_membership)):
    return await service.get_household_week(session, me.household_id, week_id)
