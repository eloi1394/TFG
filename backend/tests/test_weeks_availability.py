"""Block 2 (CA3 coding plan): starting a week, the draft week following the household, availability, setup status."""
from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app.db import async_session_maker
from app.models import Frequency, Household, Task, WeekMember, WeekStatus
from app.services.weeks import coming_monday, start_week
from app.errors import RuleViolation
from conftest import household_with, set_status, signed_in

FREE = [60, 60, 60, 60, 60, 120, 120]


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
    (alex, sam), ids = await household_with("Alex", "Sam")
    await alex.put("/api/households/me/split", json={"tolerance_pct": 10, "shares": [
        {"user_id": ids["Alex"], "share_pct": 60}, {"user_id": ids["Sam"], "share_pct": 40}]})
    response = await alex.post("/api/weeks")
    assert response.status_code == 201, response.text
    week = response.json()
    assert week["status"] == "draft" and week["tolerance_pct"] == 10
    assert date.fromisoformat(week["start_date"]).weekday() == 0
    assert await week_shares(week["id"]) == [40, 60]
    assert (await sam.get("/api/weeks/current")).json()["id"] == week["id"]  # members see it too


async def test_only_one_week_being_prepared():
    (alex,), _ = await household_with("Alex")
    await alex.post("/api/weeks")
    response = await alex.post("/api/weeks")
    assert response.status_code == 409 and response.json() == {"detail": "WEEK_ALREADY_OPEN"}


# --- the next week can be prepared while one runs (U2) ---

async def test_the_next_week_can_be_started_while_one_runs():
    (alex, sam), _ = await household_with("Alex", "Sam")
    running = (await alex.post("/api/weeks", json={})).json()
    await alex.post(f"/api/weeks/{running['id']}/tasks",
                    json={"name": "Cooking", "duration_min": 30, "frequency": "each_day", "days": [0, 1, 2, 3, 4, 5, 6]})
    await set_status(running["id"], WeekStatus.confirmed)
    response = await alex.post("/api/weeks", json={"copy_last_week_tasks": True})
    assert response.status_code == 201
    upcoming = response.json()
    assert upcoming["status"] == "draft"
    assert date.fromisoformat(upcoming["start_date"]) == date.fromisoformat(running["start_date"]) + timedelta(days=7)
    assert [t["name"] for t in (await alex.get(f"/api/weeks/{upcoming['id']}/tasks")).json()] == ["Cooking"]
    # the week in course is still the running one, for everyone
    for c in (alex, sam):
        assert (await c.get("/api/weeks/current")).json()["id"] == running["id"]
    # ... which stays locked, while the next one takes edits
    locked = await alex.put(f"/api/weeks/{running['id']}/availability/me", json={"free_min": [60] * 7})
    assert locked.status_code == 409 and locked.json() == {"detail": "WEEK_NOT_DRAFT"}
    assert (await sam.put(f"/api/weeks/{upcoming['id']}/availability/me", json={"free_min": [60] * 7})).status_code == 200


async def test_the_next_week_can_be_confirmed_before_the_running_one_closes():
    (alex,), _ = await household_with("Alex")
    running = (await alex.post("/api/weeks")).json()
    await set_status(running["id"], WeekStatus.confirmed)
    upcoming = (await alex.post("/api/weeks")).json()
    await set_status(upcoming["id"], WeekStatus.confirmed)          # two confirmed weeks at once
    following = await alex.post("/api/weeks")                       # and a third can be prepared
    assert following.status_code == 201
    assert (await alex.get("/api/weeks/current")).json()["id"] == running["id"]   # the earliest is in course
    await set_status(running["id"], WeekStatus.closed)
    assert (await alex.get("/api/weeks/current")).json()["id"] == upcoming["id"]


async def test_a_new_split_and_a_new_member_reach_the_week_being_prepared_not_the_running_one():
    (alex, sam), ids = await household_with("Alex", "Sam")
    running = (await alex.post("/api/weeks")).json()
    await set_status(running["id"], WeekStatus.confirmed)
    upcoming = (await alex.post("/api/weeks")).json()
    response = await alex.put("/api/households/me/split", json={"tolerance_pct": 10, "shares": [
        {"user_id": ids["Alex"], "share_pct": 70}, {"user_id": ids["Sam"], "share_pct": 30}]})
    assert response.status_code == 200
    assert sorted(await week_shares(running["id"])) != [30, 70]
    assert sorted(await week_shares(upcoming["id"])) == [30, 70]
    code = (await alex.get("/api/households/me")).json()["join_code"]
    newcomer = await signed_in("new@example.com", "Nia")
    assert (await newcomer.post("/api/households/join", json={"code": code})).status_code == 200
    assert len(await week_shares(upcoming["id"])) == 3
    assert len(await week_shares(running["id"])) == 2


async def test_the_next_week_starts_after_the_last_one():
    (alex,), _ = await household_with("Alex")
    household_id = (await alex.get("/api/households/me")).json()["id"]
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


async def test_a_household_setting_up_mid_week_can_start_this_week():
    """Audit B1: testers who set up on a Wednesday start the week under way, not the next one."""
    (alex,), _ = await household_with("Alex")
    household_id = (await alex.get("/api/households/me")).json()["id"]
    async with async_session_maker() as session:
        household = await session.get(Household, household_id)
        await session.refresh(household, ["memberships"])
        wednesday = date(2027, 1, 6)
        week = await start_week(session, household, today=wednesday, this_week=True)
        assert week.start_date == date(2027, 1, 4)
        week.status = WeekStatus.closed
        await session.commit()
        with pytest.raises(RuleViolation) as refused:                  # that week exists now
            await start_week(session, household, today=wednesday, this_week=True)
        assert refused.value.code == "THIS_WEEK_TAKEN"
        assert (await start_week(session, household, today=wednesday)).start_date == date(2027, 1, 11)


async def test_a_week_started_mid_week_plans_nothing_on_the_days_already_past():
    """Polish A4: found by the tester run. Started on a Wednesday with 0 free time on Monday and Tuesday (as the
    dialog says), an every-day task must not make the plan impossible: the past days get no occurrences."""
    from app.services.planning import generate
    from app.services.week_data import load_week_data
    from app.models import Availability
    (alex,), ids = await household_with("Alex")
    household_id = (await alex.get("/api/households/me")).json()["id"]
    async with async_session_maker() as session:
        household = await session.get(Household, household_id)
        await session.refresh(household, ["memberships"])
        week = await start_week(session, household, today=date(2027, 1, 6), this_week=True)
        assert week.first_day == 2
        session.add_all([
            Task(week_id=week.id, name="Cooking", duration_min=30, frequency=Frequency.each_day, days_mask=127),
            Task(week_id=week.id, name="Bins", duration_min=10, frequency=Frequency.once, days_mask=0b11),  # Mon/Tue
            Task(week_id=week.id, name="Shop", duration_min=60, frequency=Frequency.once, days_mask=127),
        ])
        session.add_all([Availability(week_id=week.id, user_id=__import__("uuid").UUID(ids["Alex"]), weekday=d, free_min=0 if d < 2 else 180)
                         for d in range(7)])
        await session.commit()
        data = await load_week_data(session, week)
        days = sorted(d for o in data.plan_input.occurrences for d in o.days)
        assert days and min(days) == 2                                  # nothing on Monday or Tuesday
        assert len(data.plan_input.occurrences) == 5 + 1                # cooking Wed-Sun, the shop; not the bins
        plan = await generate(session, week)
        assert not plan.problems and all(a.weekday >= 2 for a in plan.assignments)
    assert (await alex.get("/api/weeks")).json()[0]["first_day"] == 2


async def test_this_week_through_the_api_is_refused_when_a_later_week_exists():
    (alex,), _ = await household_with("Alex")
    await alex.post("/api/weeks")                                      # a draft from the coming Monday
    week = (await alex.get("/api/weeks")).json()[0]
    await set_status(week["id"], WeekStatus.closed)
    response = await alex.post("/api/weeks", json={"this_week": True})   # a later week exists: can't go before it
    assert response.status_code == 409 and response.json()["detail"] == "THIS_WEEK_TAKEN"


# --- a draft week follows the household; a confirmed one doesn't ---

async def test_draft_week_follows_a_new_split_but_a_confirmed_week_keeps_its_own():
    (alex, _sam), ids = await household_with("Alex", "Sam")
    week = (await alex.post("/api/weeks")).json()
    split = lambda a, s: {"tolerance_pct": 5, "shares": [{"user_id": ids["Alex"], "share_pct": a},
                                                          {"user_id": ids["Sam"], "share_pct": s}]}
    await alex.put("/api/households/me/split", json=split(70, 30))
    assert await week_shares(week["id"]) == [30, 70]
    await set_status(week["id"], WeekStatus.confirmed)
    await alex.put("/api/households/me/split", json=split(50, 50))
    assert await week_shares(week["id"]) == [30, 70]


async def test_someone_who_joins_during_a_draft_week_is_part_of_it():
    (alex,), _ = await household_with("Alex")
    week = (await alex.post("/api/weeks")).json()
    code = (await alex.get("/api/households/me")).json()["join_code"]
    kim = await signed_in("kim@example.com", "Kim")
    await kim.post("/api/households/join", json={"code": code})
    setup = (await kim.get(f"/api/weeks/{week['id']}/setup")).json()
    assert [m["display_name"] for m in setup["members"]] == ["Alex", "Kim"]
    assert setup["missing_availability"] == ["Alex", "Kim"]


# --- availability (S3) ---

async def test_availability_is_saved_per_member():
    (alex, sam), _ = await household_with("Alex", "Sam")
    week = (await alex.post("/api/weeks")).json()
    first = (await sam.get(f"/api/weeks/{week['id']}/availability/me")).json()
    assert first == {"free_min": [0] * 7, "saved": False, "prefilled_from": None}
    response = await sam.put(f"/api/weeks/{week['id']}/availability/me", json={"free_min": FREE})
    assert response.status_code == 200 and response.json()["saved"] is True
    assert (await sam.get(f"/api/weeks/{week['id']}/availability/me")).json()["free_min"] == FREE
    # Alex's is untouched: each member only ever writes their own
    assert (await alex.get(f"/api/weeks/{week['id']}/availability/me")).json()["saved"] is False


async def test_availability_is_prefilled_from_last_week_but_not_counted_as_set():
    (alex,), _ = await household_with("Alex")
    last = (await alex.post("/api/weeks")).json()
    await alex.put(f"/api/weeks/{last['id']}/availability/me", json={"free_min": FREE})
    await set_status(last["id"], WeekStatus.closed)
    week = (await alex.post("/api/weeks")).json()
    mine = (await alex.get(f"/api/weeks/{week['id']}/availability/me")).json()
    assert mine == {"free_min": FREE, "saved": False, "prefilled_from": last["start_date"]}
    assert (await alex.get(f"/api/weeks/{week['id']}/setup")).json()["missing_availability"] == ["Alex"]


@pytest.mark.parametrize("free_min", [[60] * 6, [60] * 6 + [1441]])
async def test_invalid_availability_is_rejected(free_min):
    (alex,), _ = await household_with("Alex")
    week = (await alex.post("/api/weeks")).json()
    response = await alex.put(f"/api/weeks/{week['id']}/availability/me", json={"free_min": free_min})
    assert response.status_code == 422


@pytest.mark.parametrize("status, code", [(WeekStatus.confirmed, "WEEK_NOT_DRAFT"), (WeekStatus.closed, "WEEK_CLOSED")])
async def test_availability_only_changes_in_a_draft_week(status, code):
    (alex,), _ = await household_with("Alex")
    week = (await alex.post("/api/weeks")).json()
    await set_status(week["id"], status)
    response = await alex.put(f"/api/weeks/{week['id']}/availability/me", json={"free_min": FREE})
    assert response.status_code == 409 and response.json() == {"detail": code}


# --- setup status (S2) ---

async def test_setup_counts_task_minutes_and_is_ready_only_when_everyone_set_their_time():
    (alex, sam), _ = await household_with("Alex", "Sam")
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
    (alex,), _ = await household_with("Alex")
    week = (await alex.post("/api/weeks")).json()
    async with async_session_maker() as session:
        session.add(Task(week_id=week["id"], name="Big", duration_min=120, frequency=Frequency.each_day, days_mask=0b1111111))
        await session.commit()
    await alex.put(f"/api/weeks/{week['id']}/availability/me", json={"free_min": [60] * 7})
    setup = (await alex.get(f"/api/weeks/{week['id']}/setup")).json()
    assert setup["likely_overloaded"] is True and setup["ready_to_generate"] is True  # a warning, not a block


# --- U5: everyone's free time of the week

async def test_every_member_reads_everyones_saved_free_time():
    (alex, bo), ids = await household_with("Alex", "Bo")
    week = (await alex.post("/api/weeks")).json()
    await bo.put(f"/api/weeks/{week['id']}/availability/me", json={"free_min": [30, 30, 30, 30, 30, 0, 120]})
    for reader in (alex, bo):                                          # a member reads it as well as the admin
        table = (await reader.get(f"/api/weeks/{week['id']}/availability")).json()
        assert {m["display_name"]: m["free_min"] for m in table} == {
            "Alex": None, "Bo": [30, 30, 30, 30, 30, 0, 120]}          # not saved yet: no numbers shown
    assert {m["user_id"] for m in table} == {str(ids["Alex"]), str(ids["Bo"])}


async def test_a_suggestion_from_last_week_isnt_shown_to_the_others():
    (alex, bo), _ = await household_with("Alex", "Bo")
    first = (await alex.post("/api/weeks")).json()
    await bo.put(f"/api/weeks/{first['id']}/availability/me", json={"free_min": [60] * 7})
    await set_status(first["id"], WeekStatus.closed)
    second = (await alex.post("/api/weeks")).json()
    assert (await bo.get(f"/api/weeks/{second['id']}/availability/me")).json()["prefilled_from"]  # Bo's own form
    table = (await alex.get(f"/api/weeks/{second['id']}/availability")).json()
    assert {m["display_name"]: m["free_min"] for m in table}["Bo"] is None


async def test_nobody_reads_another_households_free_time():
    (alex,), _ = await household_with("Alex")
    week = (await alex.post("/api/weeks")).json()
    (bea,), _ = await household_with("Bea")
    assert (await bea.get(f"/api/weeks/{week['id']}/availability")).status_code == 404
