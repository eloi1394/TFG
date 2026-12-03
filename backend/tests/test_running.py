"""Block 6 (CA3 coding plan): running the week (UC3, US23-US25): ticking, closing, and the week's results.

The results are checked against a hand-computed example (pinned tasks, so the plan is known in advance).
"""
from datetime import date, timedelta

from test_planning import A_AWAY, ALL, example_week, household_with, task


async def confirmed(alex, base):
    plan = (await alex.post(f"{base}/plan")).json()
    assert (await alex.post(f"{base}/confirm")).status_code == 200
    return plan


def mine(plan, name):
    return [a for a in plan["assignments"] if a["display_name"] == name]


# --- ticking (US23) ---

async def test_a_member_ticks_and_unticks_their_own_task():
    alex, bo, _ids, base, _ = await example_week()
    plan = await confirmed(alex, base)
    assert all(a["id"] is not None for a in plan["assignments"])  # ids come with the plan, to tick
    task_of_bo = mine(plan, "Bo")[0]
    response = await bo.put(f"{base}/assignments/{task_of_bo['id']}", json={"done": True})
    assert response.status_code == 200, response.text
    assert response.json()["done"] is True and response.json()["done_at"] is not None
    seen = next(a for a in (await alex.get(f"{base}/plan")).json()["assignments"] if a["id"] == task_of_bo["id"])
    assert seen["done"] is True                                    # everyone sees the tick (S11)
    response = await bo.put(f"{base}/assignments/{task_of_bo['id']}", json={"done": False})
    assert response.json() == {"id": task_of_bo["id"], "done": False, "done_at": None}


async def test_nobody_ticks_someone_elses_task():
    alex, bo, _ids, base, _ = await example_week()
    plan = await confirmed(alex, base)
    response = await bo.put(f"{base}/assignments/{mine(plan, 'Alex')[0]['id']}", json={"done": True})
    assert response.status_code == 403 and response.json() == {"detail": "NOT_YOUR_TASK"}  # admins neither:
    response = await alex.put(f"{base}/assignments/{mine(plan, 'Bo')[0]['id']}", json={"done": True})
    assert response.status_code == 403


async def test_ticking_needs_a_confirmed_week():
    alex, _bo, _ids, base, week_id = await example_week()
    plan = (await alex.post(f"{base}/plan")).json()                 # generated, not confirmed
    own = mine(plan, "Alex")[0]["id"]
    response = await alex.put(f"{base}/assignments/{own}", json={"done": True})
    assert response.status_code == 409 and response.json() == {"detail": "WEEK_NOT_CONFIRMED"}
    await alex.post(f"{base}/confirm")
    await alex.post(f"{base}/close")
    response = await alex.put(f"{base}/assignments/{own}", json={"done": True})
    assert response.status_code == 409 and response.json() == {"detail": "WEEK_CLOSED"}


async def test_an_assignment_of_another_week_is_not_found():
    alex, _bo, _ids, base, _ = await example_week()
    plan = await confirmed(alex, base)
    (bea,), _ = await household_with("Bea")
    bea_week = (await bea.post("/api/weeks")).json()
    response = await bea.put(f"/api/weeks/{bea_week['id']}/assignments/{plan['assignments'][0]['id']}",
                             json={"done": True})
    assert response.status_code == 404 and response.json() == {"detail": "ASSIGNMENT_NOT_FOUND"}
    response = await bea.put(f"{base}/assignments/{plan['assignments'][0]['id']}", json={"done": True})
    assert response.status_code == 404 and response.json() == {"detail": "WEEK_NOT_FOUND"}


# --- closing (UC3 step 4) ---

async def test_admin_closes_the_week_and_a_new_one_can_start():
    alex, bo, _ids, base, _ = await example_week()
    await confirmed(alex, base)
    response = await bo.post(f"{base}/close")
    assert response.status_code == 403 and response.json() == {"detail": "ADMIN_ONLY"}
    response = await alex.post(f"{base}/close")
    assert response.status_code == 200
    closed = response.json()
    assert closed["status"] == "closed" and closed["closed_at"] is not None
    assert (await bo.get("/api/weeks/current")).json() is None
    response = await alex.post(f"{base}/close")
    assert response.status_code == 409 and response.json() == {"detail": "WEEK_CLOSED"}
    # the next week starts the Monday after the closed one
    new = (await alex.post("/api/weeks")).json()
    assert date.fromisoformat(new["start_date"]) == date.fromisoformat(closed["start_date"]) + timedelta(days=7)


async def test_a_draft_week_cant_be_closed():
    alex, _bo, _ids, base, _ = await example_week()
    await alex.post(f"{base}/plan")
    response = await alex.post(f"{base}/close")
    assert response.status_code == 409 and response.json() == {"detail": "WEEK_NOT_CONFIRMED"}


async def test_a_closed_week_never_changes():
    alex, _bo, _ids, base, _ = await example_week()
    plan = await confirmed(alex, base)
    await alex.post(f"{base}/close")
    tasks = (await alex.get(f"{base}/tasks")).json()
    for response in (await alex.post(f"{base}/tasks", json=task("Bins", 10, "once", ALL)),
                     await alex.delete(f"{base}/tasks/{tasks[0]['id']}"),
                     await alex.post(f"{base}/plan"),
                     await alex.post(f"{base}/confirm")):
        assert response.status_code == 409 and response.json() == {"detail": "WEEK_CLOSED"}
    assert (await alex.get(f"{base}/plan")).json()["assignments"] == plan["assignments"]


# --- results (US25), checked by hand ---

async def pinned_week():
    """Alex and Bo, 50 / 50 ± 5. Four pinned tasks, so the plan is known: Alex Cooking 60 (Mon) + Bins 10 (Wed)
    = 70 min; Bo Dishes 20 (Tue) + Shop 40 (Sat) = 60 min."""
    (alex, bo), ids = await household_with("Alex", "Bo")
    await alex.put("/api/households/me/split", json={"tolerance_pct": 5, "shares": [
        {"user_id": ids["Alex"], "share_pct": 50}, {"user_id": ids["Bo"], "share_pct": 50}]})
    week = (await alex.post("/api/weeks")).json()
    base = f"/api/weeks/{week['id']}"
    for t in (task("Cooking", 60, "once", [0], ids["Alex"]), task("Bins", 10, "once", [2], ids["Alex"]),
              task("Dishes", 20, "once", [1], ids["Bo"]), task("Shop", 40, "once", [5], ids["Bo"])):
        assert (await alex.post(f"{base}/tasks", json=t)).status_code == 201
    for c in (alex, bo):
        await c.put(f"{base}/availability/me", json={"free_min": [120] * 7})
    plan = await confirmed(alex, base)
    by_task = {a["task_name"]: a for a in plan["assignments"]}
    return alex, bo, base, by_task


async def test_results_match_the_hand_computed_example():
    alex, bo, base, by_task = await pinned_week()
    await alex.put(f"{base}/assignments/{by_task['Cooking']['id']}", json={"done": True})
    await bo.put(f"{base}/assignments/{by_task['Shop']['id']}", json={"done": True})
    await alex.post(f"{base}/close")

    results = (await bo.get(f"{base}/results")).json()               # every member reads them
    assert results["status"] == "closed" and results["overloaded"] is False
    # 2 of 4 tasks, 100 of 130 min
    assert (results["tasks_done"], results["tasks_planned"], results["completion_pct"]) == (2, 4, 50.0)
    assert (results["done_min"], results["planned_min"]) == (100, 130)
    members = {m["display_name"]: m for m in results["members"]}
    # Alex: 1 of 2 tasks, 60 of 70 min; 60 of the 100 min done = 60 %, agreed 50 ± 5 → +10, outside
    a, b = members["Alex"], members["Bo"]
    assert (a["tasks_done"], a["tasks_planned"], a["completion_pct"]) == (1, 2, 50.0)
    assert (a["done_min"], a["planned_min"], a["done_pct"], a["drift_pct"]) == (60, 70, 60.0, 10.0)
    assert a["within_tolerance"] is False
    # Bo: 1 of 2 tasks, 40 of 60 min; 40 % of the minutes done → -10, outside
    assert (b["tasks_done"], b["tasks_planned"], b["completion_pct"]) == (1, 2, 50.0)
    assert (b["done_min"], b["planned_min"], b["done_pct"], b["drift_pct"]) == (40, 60, 40.0, -10.0)
    assert b["within_tolerance"] is False
    # the missed tasks, by day
    assert [(m["task_name"], m["display_name"], m["weekday"]) for m in results["missed"]] == [
        ("Dishes", "Bo", 1), ("Bins", "Alex", 2)]


async def test_drift_within_the_tolerance():
    alex, bo, base, by_task = await pinned_week()
    for client, name in ((alex, "Cooking"), (alex, "Bins"), (bo, "Dishes"), (bo, "Shop")):
        await client.put(f"{base}/assignments/{by_task[name]['id']}", json={"done": True})
    results = (await alex.get(f"{base}/results")).json()             # while running: results so far
    assert results["status"] == "confirmed" and results["completion_pct"] == 100.0 and results["missed"] == []
    members = {m["display_name"]: m for m in results["members"]}
    # 70 of 130 min = 53.8 %, agreed 50 ± 5 → +3.8, inside; Bo 46.2 % → -3.8, inside
    assert (members["Alex"]["done_pct"], members["Alex"]["drift_pct"]) == (53.8, 3.8)
    assert (members["Bo"]["done_pct"], members["Bo"]["drift_pct"]) == (46.2, -3.8)
    assert members["Alex"]["within_tolerance"] and members["Bo"]["within_tolerance"]


async def test_nothing_done_gives_no_drift():
    alex, _bo, base, _ = await pinned_week()
    await alex.post(f"{base}/close")
    results = (await alex.get(f"{base}/results")).json()
    assert results["completion_pct"] == 0.0 and len(results["missed"]) == 4
    for m in results["members"]:
        assert m["done_pct"] is None and m["drift_pct"] is None and m["within_tolerance"] is False


async def test_an_overloaded_week_keeps_its_mark_in_the_results():
    alex, _bo, _ids, base, _ = await example_week(a_free=A_AWAY)
    await alex.post(f"{base}/plan")
    await alex.post(f"{base}/confirm", json={"accept_overload": True})
    await alex.post(f"{base}/close")
    assert (await alex.get(f"{base}/results")).json()["overloaded"] is True


async def test_results_need_a_confirmed_week_and_stay_in_the_household():
    alex, _bo, _ids, base, _ = await example_week()
    response = await alex.get(f"{base}/results")
    assert response.status_code == 409 and response.json() == {"detail": "WEEK_NOT_CONFIRMED"}
    await confirmed(alex, base)
    (bea,), _ = await household_with("Bea")
    response = await bea.get(f"{base}/results")
    assert response.status_code == 404 and response.json() == {"detail": "WEEK_NOT_FOUND"}
