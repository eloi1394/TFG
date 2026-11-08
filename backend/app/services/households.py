"""Household business rules (US2, US3, UC2)."""
import secrets
import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Household, Membership, Role

# No 0/O or 1/I, so a code read aloud or typed from a message is not ambiguous.
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 8
CODE_ATTEMPTS = 5


class AlreadyInHousehold(Exception):
    pass


class InvalidJoinCode(Exception):
    pass


def generate_code() -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))


async def _membership_of(session: AsyncSession, user_id: uuid.UUID) -> Membership | None:
    return await session.scalar(select(Membership).where(Membership.user_id == user_id))


async def get_my_membership(session: AsyncSession, user_id: uuid.UUID) -> Membership | None:
    """The user's membership with its household and members loaded, or None."""
    return await session.scalar(
        select(Membership)
        .where(Membership.user_id == user_id)
        .options(selectinload(Membership.household).selectinload(Household.memberships).selectinload(Membership.user))
    )


async def create_household(session: AsyncSession, user_id: uuid.UUID, name: str) -> None:
    """Create a household with a new join code; its creator becomes the first admin."""
    if await _membership_of(session, user_id):
        raise AlreadyInHousehold
    for attempt in range(CODE_ATTEMPTS):
        household = Household(name=name.strip(), join_code=generate_code())
        household.memberships.append(Membership(user_id=user_id, role=Role.admin, share_pct=100))
        session.add(household)
        try:
            await session.commit()
            return
        except IntegrityError:  # join_code collision, or the user joined a household concurrently
            await session.rollback()
            if await _membership_of(session, user_id):
                raise AlreadyInHousehold from None
            if attempt == CODE_ATTEMPTS - 1:
                raise


async def join_household(session: AsyncSession, user_id: uuid.UUID, code: str) -> None:
    """Join as a plain member. The share starts at 0 until an admin sets the split."""
    if await _membership_of(session, user_id):
        raise AlreadyInHousehold
    household = await session.scalar(select(Household).where(Household.join_code == code.strip().upper()))
    if household is None:
        raise InvalidJoinCode
    session.add(Membership(household_id=household.id, user_id=user_id, role=Role.member, share_pct=0))
    try:
        await session.commit()
    except IntegrityError:  # unique user_id: joined another household concurrently
        await session.rollback()
        raise AlreadyInHousehold from None
