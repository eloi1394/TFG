"""Block 4 (CA3 coding plan): generating the plan through the API and the database (UC1, US13, US15-US17).

The three worked examples of CA2 section 2.5.2 again, this time end to end: tasks and availability entered through
the API, the plan saved in the database and read back, problems written with names.
"""
import pytest
from sqlalchemy import select, update

from app.db import async_session_maker
from app.models import Assignment, SolverStatus, Week, WeekStatus
from conftest import signed_in

ALL = [0, 1, 2, 3, 4, 5, 6]
A_FREE = [60, 60, 60, 60, 60, 120, 120]
B_FREE = [30, 30, 30, 30, 30, 0, 120]      # Bo unavailable on Saturday
A_AWAY = [0, 0, 0, 60, 60, 120, 120]       # Alex away Monday to Wednesday


async def household_with(*names):
    clients = [await signed_in(f"{name.lower()}@example.com", name) for name in names]
    created = (await clients[0].post("/api/households", json={"name": "Home"})).json()
    for c in clients[1:]:
        assert (await c.post("/api/households/join", json={"code": created["join_code"]})).status_code == 200
    members = (await clients[0].get("/api/households/me")).json()["members"]
    return clients, {m["display_name"]: m["user_id"] for m in members}


def task(name, duration, frequency, days, pin=None):
    return {"name": name, "duration_min": duration, "frequency": frequency, "days": days, "pinned_user_id": pin}


async def example_week(a_free=A_FREE, b_free=B_FREE, shop_days=(5, 6), shop_pin=None):
    """The household of section 2.5.2: Alex 60 %, Bo 40 %, ± 5; cooking, dishes, laundry, weekly shop (420 min)."""
    (alex, bo), ids = await household_with("Alex", "Bo")
    await alex.put("/api/households/me/split", json={"tolerance_pct": 5, "shares": [
        {"user_id": ids["Alex"], "share_pct": 60}, {"user_id": ids["Bo"], "share_pct": 40}]})
    week = (await alex.post("/api/weeks")).json()
    base = f"/api/weeks/{week['id']}"
    for t in (task("Cooking", 30, "each_day", ALL), task("Dishes", 15, "each_day", ALL),
              task("Laundry", 45, "once", ALL),
              task("Weekly shop", 60, "once", list(shop_days), ids["Bo"] if shop_pin == "Bo" else None)):
        assert (await alex.post(f"{base}/tasks", json=t)).status_code == 201
    await alex.put(f"{base}/availability/me", json={"free_min": a_free})
    await bo.put(f"{base}/availability/me", json={"free_min": b_free})
    return alex, bo, ids, base, week["id"]


def by_name(plan):
    return {m["display_name"]: m for m in plan["members"]}


async def saved_assignments(week_id):
    async with async_session_maker() as session:
        week = await session.get(Week, week_id)
        rows = (await session.scalars(select(Assignment))).all()
        return week, rows


# --- the worked examples, end to end ---

async def test_example_1_feasible_week_is_generated_saved_and_read_back():
    alex, bo, ids, base, week_id = await example_week()
    response = await alex.post(f"{base}/plan")
    assert response.status_code == 200, response.text
    plan = response.json()
    assert plan["status"] == "optimal" and plan["overloaded"] is False and plan["problems"] == []
    assert plan["total_min"] == 420 and len(plan["assignments"]) == 7 + 7 + 1 + 1
    members = by_name(plan)
    for name in ("Alex", "Bo"):
        m = members[name]
        assert m["band_min"] <= m["minutes"] <= m["band_max"] and m["overload_min"] == 0
    assert members["Alex"]["minutes"] + members["Bo"]["minutes"] == 420
    # nobody on a day they're unavailable, every task on an allowed day
    shop = next(a for a in plan["assignments"] if a["task_name"] == "Weekly shop")
    assert shop["weekday"] in (5, 6)
    assert not any(a["display_name"] == "Bo" and a["weekday"] == 5 for a in plan["assignments"])

    # saved in the database, and every member reads the same plan back (decision 2)
    week, rows = await saved_assignments(week_id)
    assert week.solver_status == SolverStatus.optimal and week.plan_generated_at is not None
    assert week.solve_ms is not None and len(rows) == 16
    read_back = (await bo.get(f"{base}/plan")).json()
    assert read_back["assignments"] == plan["assignments"] and read_back["members"] == plan["members"]


async def test_example_2_overloaded_week_shows_who_is_over_and_when():
    alex, _bo, _ids, base, _ = await example_week(a_free=A_AWAY)
    plan = (await alex.post(f"{base}/plan")).json()
    assert plan["status"] == "optimal" and plan["overloaded"] is True
    members = by_name(plan)
    assert members["Bo"]["overload_by_day"] == {"0": 15, "1": 15, "2": 15}
    assert members["Bo"]["overload_min"] == 45 and members["Alex"]["overload_min"] == 0
    assert members["Alex"]["band_deviation_min"] == members["Bo"]["band_deviation_min"] == 0


async def test_example_3_impossible_week_names_the_task_and_the_person():
    alex, _bo, _ids, base, week_id = await example_week(shop_days=(5,), shop_pin="Bo")
    plan = (await alex.post(f"{base}/plan")).json()
    assert plan["status"] == "infeasible" and plan["assignments"] == []
    assert [p["message"] for p in plan["problems"]] == [
        "Weekly shop (Sat, pinned to Bo): Bo is unavailable on Saturday"]
    week, rows = await saved_assignments(week_id)
    assert week.solver_status is None and rows == []          # nothing saved
    assert (await alex.get(f"{base}/plan")).json()["status"] is None


async def test_problem_without_a_pin_says_nobody_is_available():
    (alex,), _ = await household_with("Alex")
    week = (await alex.post("/api/weeks")).json()
    base = f"/api/weeks/{week['id']}"
    await alex.post(f"{base}/tasks", json=task("Bins", 10, "once", [0]))
    await alex.put(f"{base}/availability/me", json={"free_min": [0, 60, 60, 60, 60, 60, 60]})
    plan = (await alex.post(f"{base}/plan")).json()
    assert [p["message"] for p in plan["problems"]] == ["Bins (Mon): nobody is available on Monday"]


# --- when generating is allowed ---

async def test_generate_is_blocked_until_everyone_set_their_free_time():
    (alex, _bo), _ = await household_with("Alex", "Bo")
    week = (await alex.post("/api/weeks")).json()
    base = f"/api/weeks/{week['id']}"
    await alex.post(f"{base}/tasks", json=task("Cooking", 30, "each_day", ALL))
    await alex.put(f"{base}/availability/me", json={"free_min": A_FREE})
    response = await alex.post(f"{base}/plan")
    assert response.status_code == 409 and response.json() == {"detail": "AVAILABILITY_MISSING"}


async def test_generate_needs_tasks():
    (alex,), _ = await household_with("Alex")
    week = (await alex.post("/api/weeks")).json()
    await alex.put(f"/api/weeks/{week['id']}/availability/me", json={"free_min": A_FREE})
    response = await alex.post(f"/api/weeks/{week['id']}/plan")
    assert response.status_code == 409 and response.json() == {"detail": "NO_TASKS"}


async def test_only_admins_generate_but_members_read_the_plan():
    alex, bo, _ids, base, _ = await example_week()
    response = await bo.post(f"{base}/plan")
    assert response.status_code == 403 and response.json() == {"detail": "ADMIN_ONLY"}
    await alex.post(f"{base}/plan")
    assert (await bo.get(f"{base}/plan")).json()["status"] in ("optimal", "feasible")


async def test_a_confirmed_week_is_not_generated_again():
    alex, _bo, _ids, base, week_id = await example_week()
    await alex.post(f"{base}/plan")
    async with async_session_maker() as session:
        await session.execute(update(Week).where(Week.id == week_id).values(status=WeekStatus.confirmed))
        await session.commit()
    response = await alex.post(f"{base}/plan")
    assert response.status_code == 409 and response.json() == {"detail": "WEEK_NOT_DRAFT"}


async def test_another_households_plan_is_not_found():
    _alex, _bo, _ids, base, _ = await example_week()
    (bea,), _ = await household_with("Bea")  # an admin, but of her own household
    for response in (await bea.get(f"{base}/plan"), await bea.post(f"{base}/plan")):
        assert response.status_code == 404 and response.json() == {"detail": "WEEK_NOT_FOUND"}


# --- regenerate, and edits discard the plan (decision 5) ---

async def test_regenerating_replaces_the_plan():
    alex, _bo, _ids, base, week_id = await example_week()
    await alex.post(f"{base}/plan")
    await alex.post(f"{base}/plan")
    _, rows = await saved_assignments(week_id)
    assert len(rows) == 16


@pytest.mark.parametrize("edit", ["add task", "edit task", "delete task", "availability", "split"])
async def test_an_edit_after_generating_discards_the_plan(edit):
    alex, bo, ids, base, week_id = await example_week()
    await alex.post(f"{base}/plan")
    tasks = (await alex.get(f"{base}/tasks")).json()
    if edit == "add task":
        await alex.post(f"{base}/tasks", json=task("Bins", 10, "once", ALL))
    elif edit == "edit task":
        await alex.put(f"{base}/tasks/{tasks[0]['id']}", json=task("Cooking", 40, "each_day", ALL))
    elif edit == "delete task":
        await alex.delete(f"{base}/tasks/{tasks[2]['id']}")
    elif edit == "availability":
        await bo.put(f"{base}/availability/me", json={"free_min": [60] * 7})
    else:
        await alex.put("/api/households/me/split", json={"tolerance_pct": 10, "shares": [
            {"user_id": ids["Alex"], "share_pct": 50}, {"user_id": ids["Bo"], "share_pct": 50}]})
    plan = (await bo.get(f"{base}/plan")).json()
    assert plan["status"] is None and plan["assignments"] == []
    week, rows = await saved_assignments(week_id)
    assert week.solver_status is None and week.plan_generated_at is None and rows == []


# --- NF3: a plan in at most 10 s for the largest target household ---

async def test_largest_target_household_gets_a_plan_within_10_seconds():
    names = ("Alex", "Bo", "Cai", "Dee")
    clients, ids = await household_with(*names)
    admin = clients[0]
    await admin.put("/api/households/me/split", json={"tolerance_pct": 5, "shares": [
        {"user_id": ids[n], "share_pct": s} for n, s in zip(names, (40, 30, 20, 10))]})
    week = (await admin.post("/api/weeks")).json()
    base = f"/api/weeks/{week['id']}"
    # 8 every-day tasks (56 occurrences) + 4 once-a-week tasks = 60 occurrences, a tight (overloaded) week
    for i in range(8):
        await admin.post(f"{base}/tasks", json=task(f"Daily {i}", 10 + 5 * i, "each_day", ALL))
    for i in range(4):
        await admin.post(f"{base}/tasks", json=task(f"Weekly {i}", 45, "once", [5, 6], pin=ids[names[i]]))
    for c, free in zip(clients, ([90] * 7, [60] * 5 + [0, 120], [45] * 7, [30, 0, 30, 0, 30, 60, 60])):
        assert (await c.put(f"{base}/availability/me", json={"free_min": free})).status_code == 200
    plan = (await admin.post(f"{base}/plan")).json()
    assert plan["status"] in ("optimal", "feasible")
    assert len(plan["assignments"]) == 60
    assert plan["solve_ms"] <= 10_000
