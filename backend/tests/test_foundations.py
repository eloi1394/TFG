"""Block 0 (CA3 coding plan): permission checks, week lookup and the week status rules (section 2.3.4)."""
from datetime import date

import pytest

from app.db import async_session_maker
from app.deps import require_admin
from app.errors import Forbidden, RuleViolation
from app.models import Membership, Role, Week, WeekStatus
from app.services.weeks import move_to, require_confirmed, require_draft
from conftest import client, signed_in

DRAFT, CONFIRMED, CLOSED = WeekStatus.draft, WeekStatus.confirmed, WeekStatus.closed


async def household_of(c, name="Home") -> int:
    response = await c.post("/api/households", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def add_week(household_id: int, status=DRAFT, start=date(2026, 11, 30)) -> int:
    """Weeks can't be started through the API until block 2, so the tests insert them directly."""
    async with async_session_maker() as session:
        week = Week(household_id=household_id, start_date=start, status=status, tolerance_pct=5)
        session.add(week)
        await session.commit()
        return week.id


# --- permissions (NF1) ---

async def test_week_endpoints_require_login():
    assert (await client().get("/api/weeks/current")).status_code == 401


async def test_user_without_household_gets_403_with_a_code():
    c = await signed_in("a@example.com")
    response = await c.get("/api/weeks/current")
    assert response.status_code == 403
    assert response.json() == {"detail": "NOT_IN_HOUSEHOLD"}


async def test_require_admin_rejects_members_and_accepts_admins():
    with pytest.raises(Forbidden) as error:
        await require_admin(Membership(role=Role.member))
    assert error.value.code == "ADMIN_ONLY"
    admin = Membership(role=Role.admin)
    assert await require_admin(admin) is admin


# --- week lookup ---

async def test_no_current_week_until_one_is_started():
    c = await signed_in("a@example.com")
    await household_of(c)
    response = await c.get("/api/weeks/current")
    assert response.status_code == 200 and response.json() is None


async def test_current_week_is_the_open_one_not_a_closed_one():
    c = await signed_in("a@example.com")
    household = await household_of(c)
    await add_week(household, CLOSED, start=date(2026, 11, 23))
    open_week = await add_week(household, CONFIRMED, start=date(2026, 11, 30))
    body = (await c.get("/api/weeks/current")).json()
    assert body["id"] == open_week and body["status"] == "confirmed"


async def test_members_see_their_household_week():
    admin = await signed_in("a@example.com")
    household = await household_of(admin)
    week = await add_week(household)
    code = (await admin.get("/api/households/me")).json()["join_code"]
    member = await signed_in("b@example.com")
    assert (await member.post("/api/households/join", json={"code": code})).status_code == 200
    response = await member.get(f"/api/weeks/{week}")
    assert response.status_code == 200 and response.json()["status"] == "draft"


async def test_another_households_week_looks_like_a_missing_one():
    a = await signed_in("a@example.com")
    week_of_a = await add_week(await household_of(a, "A's home"))
    b = await signed_in("b@example.com")
    await household_of(b, "B's home")
    other = await b.get(f"/api/weeks/{week_of_a}")
    missing = await b.get("/api/weeks/999999")
    assert other.status_code == missing.status_code == 404
    assert other.json() == missing.json() == {"detail": "WEEK_NOT_FOUND"}


# --- week status rules (section 2.3.4) ---

@pytest.mark.parametrize("status, code", [(DRAFT, None), (CONFIRMED, "WEEK_NOT_DRAFT"), (CLOSED, "WEEK_CLOSED")])
def test_only_a_draft_week_can_be_edited(status, code):
    check_guard(require_draft, status, code)


@pytest.mark.parametrize("status, code", [(DRAFT, "WEEK_NOT_CONFIRMED"), (CONFIRMED, None), (CLOSED, "WEEK_CLOSED")])
def test_only_a_confirmed_week_can_be_ticked_or_closed(status, code):
    check_guard(require_confirmed, status, code)


def check_guard(guard, status, code):
    week = Week(status=status)
    if code is None:
        guard(week)
    else:
        with pytest.raises(RuleViolation) as error:
            guard(week)
        assert error.value.code == code


def test_week_moves_draft_to_confirmed_to_closed_and_records_when():
    week = Week(status=DRAFT)
    move_to(week, CONFIRMED)
    assert week.status == CONFIRMED and week.confirmed_at is not None and week.closed_at is None
    move_to(week, CLOSED)
    assert week.status == CLOSED and week.closed_at is not None


@pytest.mark.parametrize("start, target", [
    (DRAFT, CLOSED),          # a week can't be closed without a confirmed plan
    (CONFIRMED, DRAFT),       # never back
    (CLOSED, DRAFT), (CLOSED, CONFIRMED),
    (DRAFT, DRAFT),           # not a change
])
def test_other_status_changes_are_refused(start, target):
    week = Week(status=start)
    with pytest.raises(RuleViolation) as error:
        move_to(week, target)
    assert error.value.code == "WEEK_STATUS_CHANGE_NOT_ALLOWED"
    assert week.status == start
