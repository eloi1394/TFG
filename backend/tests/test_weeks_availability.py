"""Block 2 (CA3 coding plan): starting a week, the draft week following the household, availability, setup status."""
from datetime import date, timedelta

import pytest
from sqlalchemy import select, update

from app.db import async_session_maker
from app.models import Frequency, Household, Task, Week, WeekMember, WeekStatus
from app.services.weeks import coming_monday, start_week
from conftest import signed_in

FREE = [60, 60, 60, 60, 60, 120, 120]


async def household_with(*names):
    clients = [await signed_in(f"{name.lower()}@example.com", name) for name in names]
    created = (await clients[0].post("/api/households", json={"name": "Home"})).json()
    for c in clients[1:]:
        assert (await c.post("/api/households/join", json={"code": created["join_code"]})).status_code == 200
    members = (await clients[0].get("/api/households/me")).json()["members"]
    return clients, {m["display_name"]: m["user_id"] for m in members}, created["id"]


async def set_status(week_id, status):
    async with async_session_maker() as session:
        await session.execute(update(Week).where(Week.id == week_id).values(status=status))
        await session.commit()


async def week_shares(week_id):
    async with async_session_maker() as session:
        rows = (await session.scalars(select(WeekMember).where(WeekMember.week_id == week_id))).all()
        return sorted(r.share_pct for r in rows)


# --- starting a week (S1) ---

@pytest.mark.parametrize("today, monday", [
    (date(2026, 11, 30), date(2026, 11, 30)),   # Monday: this week
    (date(2026, 11, 27), date(2026, 11, 30)),   # Friday: next Monday
    (date(2026, 12, 6), date(2026, 12, 7)),     # Sunday: tomorrow
])
def test_a_week_starts_on_the_coming_monday(today, monday):
    assert coming_monday(today) == monday


async def test_admin_starts_a_draft_week_with_the_household_split():
    (alex, sam), ids, _ = await household_with("Alex", "Sam")
    await alex.put("/api/households/me/split", json={"tolerance_pct": 10, "shares": [
        {"user_id": ids["Alex"], "share_pct": 60}, {"user_id": ids["Sam"], "share_pct": 40}]})
    response = await alex.post("/api/weeks")
    assert response.status_code == 201, response.text
    week = response.json()
    assert week["status"] == "draft" and week["tolerance_pct"] == 10
    assert date.fromisoformat(week["start_date"]).weekday() == 0
    assert await week_shares(week["id"]) == [40, 60]
    assert (await sam.get("/api/weeks/current")).json()["id"] == week["id"]  # members see it too


async def test_a_member_cannot_start_a_week():
    (_alex, sam), _, _ = await household_with("Alex", "Sam")
    response = await sam.post("/api/weeks")
    assert response.status_code == 403 and response.json() == {"detail": "ADMIN_ONLY"}


async def test_only_one_open_week():
    (alex,), _, _ = await household_with("Alex")
    first = (await alex.post("/api/weeks")).json()
    await set_status(first["id"], WeekStatus.confirmed)
    response = await alex.post("/api/weeks")
    assert response.status_code == 409 and response.json() == {"detail": "WEEK_ALREADY_OPEN"}


async def test_the_next_week_starts_after_the_last_one():
    (alex,), _, household_id = await household_with("Alex")
    async with async_session_maker() as session:
        household = await session.get(Household, household_id, options=[])
        await session.refresh(household, ["memberships"])
        friday = date(2026, 11, 27)
        first = await start_week(session, household, today=friday)
        first.status = WeekStatus.closed
        await session.commit()
        second = await start_week(session, household, today=friday)  # closed early: same coming Monday
        assert first.start_date == date(2026, 11, 30)
        assert second.start_date == first.start_date + timedelta(days=7)


# --- a draft week follows the household; a confirmed one doesn't ---

async def test_draft_week_follows_a_new_split_but_a_confirmed_week_keeps_its_own():
    (alex, _sam), ids, _ = await household_with("Alex", "Sam")
    week = (await alex.post("/api/weeks")).json()
    split = lambda a, s: {"tolerance_pct": 5, "shares": [{"user_id": ids["Alex"], "share_pct": a},
                                                          {"user_id": ids["Sam"], "share_pct": s}]}
    await alex.put("/api/households/me/split", json=split(70, 30))
    assert await week_shares(week["id"]) == [30, 70]
    await set_status(week["id"], WeekStatus.confirmed)
    await alex.put("/api/households/me/split", json=split(50, 50))
    assert await week_shares(week["id"]) == [30, 70]


async def test_someone_who_joins_during_a_draft_week_is_part_of_it():
    (alex,), _, _ = await household_with("Alex")
    week = (await alex.post("/api/weeks")).json()
    code = (await alex.get("/api/households/me")).json()["join_code"]
    kim = await signed_in("kim@example.com", "Kim")
    await kim.post("/api/households/join", json={"code": code})
    setup = (await kim.get(f"/api/weeks/{week['id']}/setup")).json()
    assert [m["display_name"] for m in setup["members"]] == ["Alex", "Kim"]
    assert setup["missing_availability"] == ["Alex", "Kim"]


# --- availability (S3) ---

async def test_availability_is_saved_per_member():
    (alex, sam), _, _ = await household_with("Alex", "Sam")
    week = (await alex.post("/api/weeks")).json()
    first = (await sam.get(f"/api/weeks/{week['id']}/availability/me")).json()
    assert first == {"free_min": [0] * 7, "saved": False, "prefilled_from": None}
    response = await sam.put(f"/api/weeks/{week['id']}/availability/me", json={"free_min": FREE})
    assert response.status_code == 200 and response.json()["saved"] is True
    assert (await sam.get(f"/api/weeks/{week['id']}/availability/me")).json()["free_min"] == FREE
    # Alex's is untouched: each member only ever writes their own
    assert (await alex.get(f"/api/weeks/{week['id']}/availability/me")).json()["saved"] is False


async def test_availability_is_prefilled_from_last_week_but_not_counted_as_set():
    (alex,), _, _ = await household_with("Alex")
    last = (await alex.post("/api/weeks")).json()
    await alex.put(f"/api/weeks/{last['id']}/availability/me", json={"free_min": FREE})
    await set_status(last["id"], WeekStatus.closed)
    week = (await alex.post("/api/weeks")).json()
    mine = (await alex.get(f"/api/weeks/{week['id']}/availability/me")).json()
    assert mine == {"free_min": FREE, "saved": False, "prefilled_from": last["start_date"]}
    assert (await alex.get(f"/api/weeks/{week['id']}/setup")).json()["missing_availability"] == ["Alex"]


@pytest.mark.parametrize("free_min", [[60] * 6, [60] * 8, [60] * 6 + [-1], [60] * 6 + [1441]])
async def test_invalid_availability_is_rejected(free_min):
    (alex,), _, _ = await household_with("Alex")
    week = (await alex.post("/api/weeks")).json()
    response = await alex.put(f"/api/weeks/{week['id']}/availability/me", json={"free_min": free_min})
    assert response.status_code == 422


@pytest.mark.parametrize("status, code", [(WeekStatus.confirmed, "WEEK_NOT_DRAFT"), (WeekStatus.closed, "WEEK_CLOSED")])
async def test_availability_only_changes_in_a_draft_week(status, code):
    (alex,), _, _ = await household_with("Alex")
    week = (await alex.post("/api/weeks")).json()
    await set_status(week["id"], status)
    response = await alex.put(f"/api/weeks/{week['id']}/availability/me", json={"free_min": FREE})
    assert response.status_code == 409 and response.json() == {"detail": code}


async def test_another_households_week_is_not_found():
    (alex,), _, _ = await household_with("Alex")
    week = (await alex.post("/api/weeks")).json()
    (bea,), _, _ = await household_with("Bea")
    for response in (await bea.get(f"/api/weeks/{week['id']}/setup"),
                     await bea.get(f"/api/weeks/{week['id']}/availability/me"),
                     await bea.put(f"/api/weeks/{week['id']}/availability/me", json={"free_min": FREE})):
        assert response.status_code == 404 and response.json() == {"detail": "WEEK_NOT_FOUND"}


# --- setup status (S2) ---

async def test_setup_counts_task_minutes_and_is_ready_only_when_everyone_set_their_time():
    (alex, sam), _, _ = await household_with("Alex", "Sam")
    week = (await alex.post("/api/weeks")).json()
    async with async_session_maker() as session:  # tasks come through the API in block 3
        session.add_all([
            Task(week_id=week["id"], name="Cooking", duration_min=30, frequency=Frequency.each_day, days_mask=0b1111111),
            Task(week_id=week["id"], name="Shop", duration_min=60, frequency=Frequency.once, days_mask=0b1100000),
        ])
        await session.commit()
    url = f"/api/weeks/{week['id']}/setup"
    setup = (await alex.get(url)).json()
    assert (setup["task_count"], setup["task_min"]) == (2, 7 * 30 + 60)
    assert setup["missing_availability"] == ["Alex", "Sam"] and setup["ready_to_generate"] is False

    await alex.put(f"/api/weeks/{week['id']}/availability/me", json={"free_min": FREE})
    assert (await alex.get(url)).json()["missing_availability"] == ["Sam"]

    await sam.put(f"/api/weeks/{week['id']}/availability/me", json={"free_min": [10] * 7})
    setup = (await alex.get(url)).json()
    assert setup["missing_availability"] == [] and setup["ready_to_generate"] is True
    assert setup["free_min"] == sum(FREE) + 70
    assert setup["likely_overloaded"] is False


async def test_setup_warns_when_tasks_exceed_free_time():
    (alex,), _, _ = await household_with("Alex")
    week = (await alex.post("/api/weeks")).json()
    async with async_session_maker() as session:
        session.add(Task(week_id=week["id"], name="Big", duration_min=120, frequency=Frequency.each_day, days_mask=0b1111111))
        await session.commit()
    await alex.put(f"/api/weeks/{week['id']}/availability/me", json={"free_min": [60] * 7})
    setup = (await alex.get(f"/api/weeks/{week['id']}/setup")).json()
    assert setup["likely_overloaded"] is True and setup["ready_to_generate"] is True  # a warning, not a block
