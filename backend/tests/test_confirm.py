"""Block 5 (CA3 coding plan): confirming the plan (UC1 step 5, US14, US18, decision 4) and what it freezes.

After confirming, the week only changes through ticking (section 2.3.4): tasks, availability, generating, the
split and the members are all frozen, even when the household changes.
"""
import pytest
from sqlalchemy import select

from app.db import async_session_maker
from app.models import Week, WeekMember
from conftest import signed_in
from test_planning import A_AWAY, ALL, example_week, household_with, saved_assignments, task


async def test_admin_confirms_a_feasible_plan():
    alex, bo, _ids, base, week_id = await example_week()
    plan = (await alex.post(f"{base}/plan")).json()
    response = await alex.post(f"{base}/confirm")
    assert response.status_code == 200, response.text
    week = response.json()
    assert week["status"] == "confirmed" and week["confirmed_at"] is not None
    assert (await bo.get("/api/weeks/current")).json()["status"] == "confirmed"
    # the confirmed plan is the generated one, for every member
    read_back = (await bo.get(f"{base}/plan")).json()
    assert read_back["status"] == plan["status"] and read_back["assignments"] == plan["assignments"]
    _, rows = await saved_assignments(week_id)
    assert len(rows) == 16


async def test_confirm_needs_a_generated_plan():
    alex, _bo, _ids, base, _ = await example_week()
    response = await alex.post(f"{base}/confirm")
    assert response.status_code == 409 and response.json() == {"detail": "NO_PLAN_TO_CONFIRM"}


async def test_an_impossible_week_cant_be_confirmed():
    alex, _bo, _ids, base, _ = await example_week(shop_days=(5,), shop_pin="Bo")
    assert (await alex.post(f"{base}/plan")).json()["status"] == "infeasible"
    response = await alex.post(f"{base}/confirm", json={"accept_overload": True})
    assert response.status_code == 409 and response.json() == {"detail": "NO_PLAN_TO_CONFIRM"}


async def test_a_discarded_plan_cant_be_confirmed():
    alex, _bo, _ids, base, _ = await example_week()
    await alex.post(f"{base}/plan")
    await alex.post(f"{base}/tasks", json=task("Bins", 10, "once", ALL))  # discards the plan (decision 5)
    response = await alex.post(f"{base}/confirm")
    assert response.status_code == 409 and response.json() == {"detail": "NO_PLAN_TO_CONFIRM"}


async def test_an_overloaded_plan_needs_confirm_anyway():
    alex, _bo, _ids, base, _ = await example_week(a_free=A_AWAY)
    assert (await alex.post(f"{base}/plan")).json()["overloaded"] is True
    response = await alex.post(f"{base}/confirm")
    assert response.status_code == 409 and response.json() == {"detail": "OVERLOAD_NOT_ACCEPTED"}
    assert (await alex.get(f"{base}")).json()["status"] == "draft"
    response = await alex.post(f"{base}/confirm", json={"accept_overload": True})
    assert response.status_code == 200 and response.json()["status"] == "confirmed"
    assert (await alex.get(f"{base}/plan")).json()["overloaded"] is True  # the mark stays on the week


async def test_accept_overload_is_not_needed_for_a_plan_that_fits():
    alex, _bo, _ids, base, _ = await example_week()
    await alex.post(f"{base}/plan")
    response = await alex.post(f"{base}/confirm", json={"accept_overload": True})
    assert response.status_code == 200


async def test_only_admins_confirm():
    alex, bo, _ids, base, _ = await example_week()
    await alex.post(f"{base}/plan")
    response = await bo.post(f"{base}/confirm")
    assert response.status_code == 403 and response.json() == {"detail": "ADMIN_ONLY"}
    assert (await alex.get(f"{base}")).json()["status"] == "draft"


async def test_a_week_is_confirmed_only_once():
    alex, _bo, _ids, base, _ = await example_week()
    await alex.post(f"{base}/plan")
    await alex.post(f"{base}/confirm")
    response = await alex.post(f"{base}/confirm")
    assert response.status_code == 409 and response.json() == {"detail": "WEEK_NOT_DRAFT"}


async def test_another_household_cant_confirm():
    alex, _bo, _ids, base, _ = await example_week()
    await alex.post(f"{base}/plan")
    (bea,), _ = await household_with("Bea")  # an admin, but of her own household
    response = await bea.post(f"{base}/confirm")
    assert response.status_code == 404 and response.json() == {"detail": "WEEK_NOT_FOUND"}
    assert (await alex.get(f"{base}")).json()["status"] == "draft"


# --- after confirming, the week only changes through ticking ---

async def confirmed_week():
    alex, bo, ids, base, week_id = await example_week()
    plan = (await alex.post(f"{base}/plan")).json()
    assert (await alex.post(f"{base}/confirm")).status_code == 200
    return alex, bo, ids, base, week_id, plan


@pytest.mark.parametrize("edit", ["add task", "edit task", "delete task", "availability", "generate"])
async def test_a_confirmed_week_cant_be_edited(edit):
    alex, bo, _ids, base, week_id, plan = await confirmed_week()
    tasks = (await alex.get(f"{base}/tasks")).json()
    if edit == "add task":
        response = await alex.post(f"{base}/tasks", json=task("Bins", 10, "once", ALL))
    elif edit == "edit task":
        response = await alex.put(f"{base}/tasks/{tasks[0]['id']}", json=task("Cooking", 40, "each_day", ALL))
    elif edit == "delete task":
        response = await alex.delete(f"{base}/tasks/{tasks[2]['id']}")
    elif edit == "availability":
        response = await bo.put(f"{base}/availability/me", json={"free_min": [60] * 7})
    else:
        response = await alex.post(f"{base}/plan")
    assert response.status_code == 409 and response.json() == {"detail": "WEEK_NOT_DRAFT"}
    # nothing changed: same plan, same tasks
    assert (await bo.get(f"{base}/plan")).json()["assignments"] == plan["assignments"]
    assert (await alex.get(f"{base}/tasks")).json() == tasks


async def test_a_new_split_doesnt_reach_a_confirmed_week():
    alex, bo, ids, base, week_id, plan = await confirmed_week()
    response = await alex.put("/api/households/me/split", json={"tolerance_pct": 10, "shares": [
        {"user_id": ids["Alex"], "share_pct": 50}, {"user_id": ids["Bo"], "share_pct": 50}]})
    assert response.status_code == 200  # the household's split changes, for the next week
    week = (await alex.get(f"{base}")).json()
    assert week["tolerance_pct"] == 5
    read_back = (await bo.get(f"{base}/plan")).json()
    assert {m["display_name"]: m["share_pct"] for m in read_back["members"]} == {"Alex": 60, "Bo": 40}
    assert read_back["assignments"] == plan["assignments"]


async def test_someone_who_joins_after_confirming_is_not_in_the_week():
    alex, _bo, _ids, base, week_id, plan = await confirmed_week()
    code = (await alex.get("/api/households/me")).json()["join_code"]
    cai = await signed_in("cai@example.com", "Cai")
    assert (await cai.post("/api/households/join", json={"code": code})).status_code == 200
    async with async_session_maker() as session:
        members = (await session.scalars(select(WeekMember).where(WeekMember.week_id == week_id))).all()
        assert len(members) == 2
        assert (await session.get(Week, week_id)).solver_status is not None
    response = await cai.put(f"{base}/availability/me", json={"free_min": [60] * 7})
    assert response.status_code == 409 and response.json() == {"detail": "WEEK_NOT_DRAFT"}
    assert (await alex.get(f"{base}/plan")).json()["assignments"] == plan["assignments"]
