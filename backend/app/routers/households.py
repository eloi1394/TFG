"""Household endpoints. Every endpoint works on the logged-in user's own household only (NF1)."""
import uuid

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_async_session
from app.deps import current_membership, require_admin
from app.models import Membership, Role, User
from app.schemas import (MEMBER_COLOR_COUNT, ColorUpdate, HouseholdCreate, HouseholdDelete, HouseholdJoin,
                         HouseholdRead, HouseholdRename, MemberRead, RoleUpdate, SplitUpdate)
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
            MemberRead(user_id=m.user_id, display_name=m.user.display_name, role=m.role, share_pct=m.share_pct,
                       # the chosen colour, otherwise by order of joining (as before U8)
                       color_index=m.color_index if m.color_index is not None else i % MEMBER_COLOR_COUNT)
            for i, m in enumerate(sorted(household.memberships, key=lambda m: m.id))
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
    """409 ALREADY_IN_HOUSEHOLD."""
    user_id = user.id  # read before any commit/rollback expires the object
    await service.create_household(session, user_id, body.name)
    return await my_household(session, user_id)


@router.post("/join", response_model=HouseholdRead)
async def join_household(body: HouseholdJoin, session: AsyncSession = Depends(get_async_session),
                         user: User = Depends(current_active_user)):
    """409 ALREADY_IN_HOUSEHOLD, 404 INVALID_JOIN_CODE."""
    user_id = user.id  # read before any commit/rollback expires the object
    await service.join_household(session, user_id, body.code)
    return await my_household(session, user_id)


@router.patch("/me/members/{user_id}", response_model=HouseholdRead)
async def change_member_role(user_id: uuid.UUID, body: RoleUpdate, session: AsyncSession = Depends(get_async_session),
                             me: Membership = Depends(require_admin)):
    """Admins only (US4). 404 MEMBER_NOT_FOUND if the user isn't in this household; 409 LAST_ADMIN."""
    my_id = me.user_id
    await service.set_role(session, me, user_id, body.role)
    return await my_household(session, my_id)


@router.delete("/me/members/{user_id}", response_model=HouseholdRead)
async def remove_member(user_id: uuid.UUID, session: AsyncSession = Depends(get_async_session),
                        me: Membership = Depends(require_admin)):
    """Admins only (audit B12): the same rules as leaving. 404 MEMBER_NOT_FOUND; 409 USE_LEAVE for oneself."""
    my_id = me.user_id
    await service.remove_member(session, me, user_id)
    return await my_household(session, my_id)


@router.put("/me/split", response_model=HouseholdRead)
async def change_split(body: SplitUpdate, session: AsyncSession = Depends(get_async_session),
                       me: Membership = Depends(require_admin)):
    """Admins only (US7). 409 SHARES_MUST_LIST_EVERY_MEMBER or SHARES_MUST_ADD_UP_TO_100."""
    my_id = me.user_id
    await service.set_split(session, me, body.tolerance_pct, [(s.user_id, s.share_pct) for s in body.shares])
    return await my_household(session, my_id)


# --- U8: the household page ---

@router.patch("/me", response_model=HouseholdRead)
async def rename_household(body: HouseholdRename, session: AsyncSession = Depends(get_async_session),
                           me: Membership = Depends(require_admin)):
    my_id = me.user_id
    await service.rename(session, me, body.name)
    return await my_household(session, my_id)


@router.post("/me/join-code", response_model=HouseholdRead)
async def make_new_join_code(session: AsyncSession = Depends(get_async_session),
                             me: Membership = Depends(require_admin)):
    """Admins only: a new join code; the old one stops working."""
    my_id = me.user_id
    await service.new_join_code(session, me)
    return await my_household(session, my_id)


@router.put("/me/color", response_model=HouseholdRead)
async def choose_my_color(body: ColorUpdate, session: AsyncSession = Depends(get_async_session),
                          me: Membership = Depends(current_membership)):
    """Any member chooses their own colour."""
    my_id = me.user_id
    await service.set_color(session, me, body.color_index)
    return await my_household(session, my_id)


@router.post("/me/leave", status_code=status.HTTP_204_NO_CONTENT)
async def leave_household(session: AsyncSession = Depends(get_async_session),
                          me: Membership = Depends(current_membership)):
    """409 ONLY_MEMBER (delete it instead) or LAST_ADMIN."""
    await service.leave(session, me)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
async def delete_household(body: HouseholdDelete, session: AsyncSession = Depends(get_async_session),
                           me: Membership = Depends(require_admin)):
    """Admins only; the household's name typed to confirm (409 NAME_DOES_NOT_MATCH). Deletes its weeks too."""
    await service.delete_household(session, me, body.confirm_name)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
