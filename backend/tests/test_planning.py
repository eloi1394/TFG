"""Block 4 (CA3 coding plan): generating the plan through the API and the database (UC1, US13, US15-US17).

The three worked examples of CA2 section 2.5.2 again, this time end to end: tasks and availability entered through
the API, the plan saved in the database and read back, problems written with names.
"""
import pytest

from app.models import SolverStatus
from conftest import A_AWAY, ALL, A_FREE, example_week, household_with, saved_assignments, task


def by_name(plan):
    return {m["display_name"]: m for m in plan["members"]}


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


# --- regenerate, and edits discard the plan (decision 5) ---

async def test_regenerating_replaces_the_plan():
    alex, _bo, _ids, base, week_id = await example_week()
    first = (await alex.post(f"{base}/plan")).json()
    second = (await alex.post(f"{base}/plan")).json()
    _, rows = await saved_assignments(week_id)
    assert len(rows) == 16                                     # the old assignments were deleted, not kept
    assert second["generated_at"] != first["generated_at"]   # and the second plan was saved over the first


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
