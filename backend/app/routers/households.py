"""Household endpoints. Every endpoint works on the logged-in user's own household only (NF1)."""
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_async_session
from app.deps import require_admin
from app.models import Membership, Role, User
from app.schemas import HouseholdCreate, HouseholdJoin, HouseholdRead, MemberRead, RoleUpdate, SplitUpdate
from app.services import households as service
from app.users import current_active_user

router = APIRouter(prefix="/households", tags=["households"])


def to_read(me: Membership) -> HouseholdRead:
    household = me.household
    return HouseholdRead(
        id=household.id,
        name=household.name,
        tolerance_pct=household.tolerance_pct,
        my_role=me.role,
        join_code=household.join_code if me.role == Role.admin else None,
        members=[
            MemberRead(user_id=m.user_id, display_name=m.user.display_name, role=m.role, share_pct=m.share_pct)
            for m in sorted(household.memberships, key=lambda m: m.id)
        ],
    )


async def my_household(session: AsyncSession, user_id: uuid.UUID) -> HouseholdRead:
    # A fresh read: identity-map copies from the write that just happened may be stale.
    session.expire_all()
    return to_read(await service.get_my_membership(session, user_id))


@router.get("/me", response_model=HouseholdRead | None)
async def read_my_household(session: AsyncSession = Depends(get_async_session),
                            user: User = Depends(current_active_user)):
    me = await service.get_my_membership(session, user.id)
    return to_read(me) if me else None


@router.post("", response_model=HouseholdRead, status_code=status.HTTP_201_CREATED)
async def create_household(body: HouseholdCreate, session: AsyncSession = Depends(get_async_session),
                           user: User = Depends(current_active_user)):
    user_id = user.id  # read before any commit/rollback expires the object
    try:
        await service.create_household(session, user_id, body.name)
    except service.AlreadyInHousehold:
        raise HTTPException(status.HTTP_409_CONFLICT, "ALREADY_IN_HOUSEHOLD") from None
    return await my_household(session, user_id)


@router.post("/join", response_model=HouseholdRead)
async def join_household(body: HouseholdJoin, session: AsyncSession = Depends(get_async_session),
                         user: User = Depends(current_active_user)):
    user_id = user.id  # read before any commit/rollback expires the object
    try:
        await service.join_household(session, user_id, body.code)
    except service.AlreadyInHousehold:
        raise HTTPException(status.HTTP_409_CONFLICT, "ALREADY_IN_HOUSEHOLD") from None
    except service.InvalidJoinCode:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "INVALID_JOIN_CODE") from None
    return await my_household(session, user_id)


@router.patch("/me/members/{user_id}", response_model=HouseholdRead)
async def change_member_role(user_id: uuid.UUID, body: RoleUpdate, session: AsyncSession = Depends(get_async_session),
                             me: Membership = Depends(require_admin)):
    """Admins only (US4). 404 MEMBER_NOT_FOUND if the user isn't in this household; 409 LAST_ADMIN."""
    my_id = me.user_id
    await service.set_role(session, me, user_id, body.role)
    return await my_household(session, my_id)


@router.put("/me/split", response_model=HouseholdRead)
async def change_split(body: SplitUpdate, session: AsyncSession = Depends(get_async_session),
                       me: Membership = Depends(require_admin)):
    """Admins only (US7). 409 SHARES_MUST_LIST_EVERY_MEMBER or SHARES_MUST_ADD_UP_TO_100."""
    my_id = me.user_id
    await service.set_split(session, me, body.tolerance_pct, [(s.user_id, s.share_pct) for s in body.shares])
    return await my_household(session, my_id)
