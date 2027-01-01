"""Household business rules (US2-US4, US7, UC2; U8: rename, new join code, colours, leave, delete)."""
import secrets
import uuid

from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.errors import NotFound, RuleViolation
from app.models import Household, Membership, Role, Task, WeekMember
from app.services.weeks import discard_plan, get_draft_week, sync_draft_week

# No 0/O or 1/I, so a code read aloud or typed from a message is not ambiguous.
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 8
CODE_ATTEMPTS = 5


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
    """Create a household with a new join code; its creator becomes the first admin.
    409 ALREADY_IN_HOUSEHOLD."""
    if await _membership_of(session, user_id):
        raise RuleViolation("ALREADY_IN_HOUSEHOLD")
    for attempt in range(CODE_ATTEMPTS):
        household = Household(name=name, join_code=generate_code())
        household.memberships.append(Membership(user_id=user_id, role=Role.admin, share_pct=100))
        session.add(household)
        try:
            await session.commit()
            return
        except IntegrityError:  # join_code collision, or the user joined a household concurrently
            await session.rollback()
            if await _membership_of(session, user_id):
                raise RuleViolation("ALREADY_IN_HOUSEHOLD") from None
            if attempt == CODE_ATTEMPTS - 1:
                raise


async def join_household(session: AsyncSession, user_id: uuid.UUID, code: str) -> None:
    """Join as a plain member. The share starts at 0 until an admin sets the split.
    409 ALREADY_IN_HOUSEHOLD, 404 INVALID_JOIN_CODE."""
    if await _membership_of(session, user_id):
        raise RuleViolation("ALREADY_IN_HOUSEHOLD")
    household = await session.scalar(select(Household).where(Household.join_code == code.strip().upper()))
    if household is None:
        raise NotFound("INVALID_JOIN_CODE")
    session.add(Membership(household_id=household.id, user_id=user_id, role=Role.member, share_pct=0))
    try:
        await session.flush()
        await sync_draft_week(session, household.id)  # joining while a week is prepared: part of it too
        await session.commit()
    except IntegrityError:  # unique user_id: joined another household concurrently
        await session.rollback()
        raise RuleViolation("ALREADY_IN_HOUSEHOLD") from None


async def set_role(session: AsyncSession, me: Membership, user_id: uuid.UUID, role: Role) -> None:
    """Make a member admin, or an admin a member again (US4). `me` is the acting admin's membership, with the
    household's members loaded. A household always keeps at least one admin."""
    target = next((m for m in me.household.memberships if m.user_id == user_id), None)
    if target is None:  # not a member of *this* household: same answer as a user who doesn't exist (NF1)
        raise NotFound("MEMBER_NOT_FOUND")
    if target.role == role:
        return
    admins = sum(1 for m in me.household.memberships if m.role == Role.admin)
    if target.role == Role.admin and admins == 1:
        raise RuleViolation("LAST_ADMIN")
    target.role = role
    await session.commit()


async def set_split(session: AsyncSession, me: Membership, tolerance_pct: int, shares: list[tuple[uuid.UUID, int]]) -> None:
    """Set the agreed split (US7): a share per member, adding up to 100, and the tolerance of the band.
    Every member must be listed once, so a member who joined meanwhile can't be left out by accident.
    A week still being prepared (draft) follows it; confirmed and closed weeks keep the split they had."""
    members = {m.user_id: m for m in me.household.memberships}
    listed = [user_id for user_id, _ in shares]
    if len(set(listed)) != len(listed) or set(listed) != set(members):
        raise RuleViolation("SHARES_MUST_LIST_EVERY_MEMBER")
    if sum(share for _, share in shares) != 100:
        raise RuleViolation("SHARES_MUST_ADD_UP_TO_100")
    for user_id, share in shares:
        members[user_id].share_pct = share
    me.household.tolerance_pct = tolerance_pct
    await session.flush()
    await sync_draft_week(session, me.household_id)  # a week still being prepared follows the new split
    await session.commit()


# --- U8: the household page ---

async def rename(session: AsyncSession, me: Membership, name: str) -> None:
    me.household.name = name
    await session.commit()


async def new_join_code(session: AsyncSession, me: Membership) -> None:
    """A new code for the household; the old one stops working (e.g. shared with the wrong person)."""
    for attempt in range(CODE_ATTEMPTS):
        me.household.join_code = generate_code()
        try:
            await session.commit()
            return
        except IntegrityError:  # collision with another household's code
            await session.rollback()
            if attempt == CODE_ATTEMPTS - 1:
                raise


async def set_color(session: AsyncSession, me: Membership, color_index: int) -> None:
    """Each member chooses their own colour (shown on every page)."""
    me.color_index = color_index
    await session.commit()


def share_out(shares: list[int], extra: int) -> list[int]:
    """Give `extra` points to the members with `shares`, in proportion to their shares (equally if they are all
    0), so the split adds up to 100 again after someone leaves. Largest remainders get the rounding points."""
    if not shares:
        return []
    weights = shares if sum(shares) else [1] * len(shares)
    exact = [extra * w / sum(weights) for w in weights]
    given = [int(e) for e in exact]
    by_remainder = sorted(range(len(shares)), key=lambda i: exact[i] - given[i], reverse=True)
    for i in by_remainder[:extra - sum(given)]:
        given[i] += 1
    return [s + g for s, g in zip(shares, given)]


async def leave(session: AsyncSession, me: Membership) -> None:
    """Leave the household (U8). The split is shared out among the others so it still adds up to 100. A week
    being prepared drops the member (their free time, pins and its plan); a confirmed week doesn't change (rule
    R6): their unticked tasks count as missed and past results keep their name.
    409 ONLY_MEMBER (delete the household instead), LAST_ADMIN (make someone else admin first)."""
    await _remove(session, me, me.household.memberships)


async def remove_member(session: AsyncSession, me: Membership, user_id: uuid.UUID) -> None:
    """An admin removes someone from the household (audit B12; decisions.md 2026-11-07), e.g. a member who joined
    by mistake or left without pressing Leave: the same rules as leaving. 404 MEMBER_NOT_FOUND; 409 USE_LEAVE for
    oneself (the Leave option says what happens)."""
    if user_id == me.user_id:
        raise RuleViolation("USE_LEAVE")
    target = next((m for m in me.household.memberships if m.user_id == user_id), None)
    if target is None:
        raise NotFound("MEMBER_NOT_FOUND")
    await _remove(session, target, me.household.memberships)


async def _remove(session: AsyncSession, me: Membership, memberships: list[Membership]) -> None:
    others = [m for m in memberships if m.user_id != me.user_id]
    if not others:
        raise RuleViolation("ONLY_MEMBER")
    if me.role == Role.admin and not any(m.role == Role.admin for m in others):
        raise RuleViolation("LAST_ADMIN")
    for m, share in zip(others, share_out([m.share_pct for m in others], me.share_pct)):
        m.share_pct = share
    week = await get_draft_week(session, me.household_id)
    if week is not None:
        await discard_plan(session, week)
        await session.execute(update(Task).where(Task.week_id == week.id, Task.pinned_user_id == me.user_id)
                              .values(pinned_user_id=None))
        await session.execute(delete(WeekMember).where(WeekMember.week_id == week.id,
                                                       WeekMember.user_id == me.user_id))  # free time cascades
    household_id = me.household_id
    await session.delete(me)
    await session.flush()
    await sync_draft_week(session, household_id)  # the week being prepared takes the new shares
    await session.commit()


async def delete_household(session: AsyncSession, me: Membership, confirm_name: str) -> None:
    """Delete the household with all its weeks (U8). The admin types its name to confirm; the members' accounts
    stay, without a household. 409 NAME_DOES_NOT_MATCH."""
    if confirm_name.strip() != me.household.name:
        raise RuleViolation("NAME_DOES_NOT_MATCH")
    await session.execute(delete(Household).where(Household.id == me.household_id))  # weeks, members… cascade
    await session.commit()
