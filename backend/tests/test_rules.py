"""Block 7 (CA3 coding plan): the rules of CA2 section 2.3.4 "Rules checked by the backend", and the test that
checks each one. Rules with no test elsewhere are tested here; the others point at their test.

| Rule (section 2.3.4) | Test |
|---|---|
| R1 The shares of a week add up to 100 % | test_household_settings.py::test_shares_must_add_up_to_100 |
| R2 An assignment's member belongs to the week, on one of the task's allowed days | test_r2_assignments_respect_members_and_days |
| R3 Nobody gets a task on a day with 0 free minutes, also when the week is overloaded | test_r3_no_task_on_an_unavailable_day |
| R4 The steps of a chain have the same days and stay in the week | not built: task chains are a Should feature |
| R5 Only admins change tasks, shares and the week status | test_permissions.py::test_a_member_cant_do_admin_actions |
| R6 A confirmed week only changes through ticking | test_confirm.py::test_a_confirmed_week_cant_be_edited |
| R7 A closed week can't change at all | test_r7_closed_week_never_changes |
"""
from conftest import A_AWAY, ALL, example_week, task


async def test_r2_assignments_respect_members_and_days():
    alex, _bo, ids, base, _ = await example_week()
    plan = (await alex.post(f"{base}/plan")).json()
    days = {t["id"]: set(t["days"]) for t in (await alex.get(f"{base}/tasks")).json()}
    assert plan["assignments"]
    for a in plan["assignments"]:
        assert a["user_id"] in ids.values()
        assert a["weekday"] in days[a["task_id"]]


async def test_r3_no_task_on_an_unavailable_day():
    # overloaded week: Alex is away Monday to Wednesday, Bo on Saturday; the overload goes to other days
    alex, _bo, _ids, base, _ = await example_week(a_free=A_AWAY)
    plan = (await alex.post(f"{base}/plan")).json()
    assert plan["overloaded"] is True
    free = {m["display_name"]: m["free_min"] for m in plan["members"]}
    for a in plan["assignments"]:
        assert free[a["display_name"]][a["weekday"]] > 0, a


async def test_r7_closed_week_never_changes():
    alex, _bo, _ids, base, _ = await example_week()
    plan = (await alex.post(f"{base}/plan")).json()
    await alex.post(f"{base}/confirm")
    await alex.post(f"{base}/close")
    tasks = (await alex.get(f"{base}/tasks")).json()
    own = next(a for a in plan["assignments"] if a["display_name"] == "Alex")
    for response in (await alex.put(f"{base}/assignments/{own['id']}", json={"done": True}),
                     await alex.post(f"{base}/tasks", json=task("Bins", 10, "once", ALL)),
                     await alex.delete(f"{base}/tasks/{tasks[0]['id']}"),
                     await alex.put(f"{base}/availability/me", json={"free_min": [60] * 7}),
                     await alex.post(f"{base}/plan"),
                     await alex.post(f"{base}/confirm"),
                     await alex.post(f"{base}/close")):
        assert response.status_code == 409 and response.json() == {"detail": "WEEK_CLOSED"}
    assert (await alex.get(f"{base}/plan")).json()["assignments"] == plan["assignments"]
