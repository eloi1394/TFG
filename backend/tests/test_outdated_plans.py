"""R1 (CA3 feedback): simultaneous plan generation, changes and confirmation can't save or confirm an outdated plan.

The solver is held until the test lets it go, so a change can land while a plan is being generated, as it could in
real use (the solver takes up to 10 s)."""
import asyncio
import threading

import pytest

from app.services import planning
from conftest import example_week, saved_assignments, task

OTHER_FREE = [90, 90, 90, 90, 90, 150, 150]


@pytest.fixture
def held_solver(monkeypatch):
    """solve() waits for release.set(); started counts the solves that are waiting."""
    release, started, real = threading.Event(), [], planning.SOLVER.solve

    def solve(plan_input):
        started.append(1)
        assert release.wait(10), "the test never let the solver go"
        return real(plan_input)

    monkeypatch.setattr(planning.SOLVER, "solve", solve)
    return release, started


async def until(condition):
    for _ in range(200):
        if condition():
            return
        await asyncio.sleep(0.02)
    raise AssertionError("timed out")


async def test_a_plan_made_while_free_time_changes_is_not_saved(held_solver):
    release, started = held_solver
    alex, bo, ids, base, week_id = await example_week()
    generating = asyncio.create_task(alex.post(f"{base}/plan"))
    await until(lambda: started)
    assert (await bo.put(f"{base}/availability/me", json={"free_min": OTHER_FREE})).status_code == 200
    release.set()
    response = await generating
    assert response.status_code == 409 and response.json()["detail"] == "WEEK_CHANGED"
    week, rows = await saved_assignments(week_id)
    assert week.solver_status is None and rows == []                 # nothing from the outdated data
    assert (await alex.post(f"{base}/plan")).status_code == 200      # generating again works


async def test_a_task_added_while_generating_also_stops_it(held_solver):
    release, started = held_solver
    alex, bo, ids, base, week_id = await example_week()
    generating = asyncio.create_task(alex.post(f"{base}/plan"))
    await until(lambda: started)
    assert (await alex.post(f"{base}/tasks", json=task("Ironing", 20, "once"))).status_code == 201
    release.set()
    assert (await generating).json()["detail"] == "WEEK_CHANGED"


async def test_two_plans_generated_at_once_only_one_is_saved(held_solver):
    release, started = held_solver
    alex, bo, ids, base, week_id = await example_week()
    first = asyncio.create_task(alex.post(f"{base}/plan"))
    second = asyncio.create_task(alex.post(f"{base}/plan"))
    await until(lambda: len(started) == 2)
    release.set()
    codes = sorted([(await first).status_code, (await second).status_code])
    assert codes == [200, 409]
    plan = (await alex.get(f"{base}/plan")).json()
    _, rows = await saved_assignments(week_id)
    assert len(rows) == len(plan["assignments"]) > 0                  # one plan, not two mixed


async def test_confirming_a_plan_that_was_generated_again_is_refused():
    alex, bo, ids, base, week_id = await example_week()
    seen = (await alex.post(f"{base}/plan")).json()
    newer = (await alex.post(f"{base}/plan")).json()                   # e.g. another admin, in another tab
    assert newer["revision"] > seen["revision"]
    response = await alex.post(f"{base}/confirm", json={"revision": seen["revision"]})
    assert response.status_code == 409 and response.json()["detail"] == "PLAN_CHANGED"
    assert (await alex.post(f"{base}/confirm", json={"revision": newer["revision"]})).status_code == 200


async def test_confirming_after_an_edit_is_refused():
    alex, bo, ids, base, week_id = await example_week()
    seen = (await alex.post(f"{base}/plan")).json()
    await bo.put(f"{base}/availability/me", json={"free_min": OTHER_FREE})     # discards the plan
    await alex.post(f"{base}/plan")                                             # and a new one is made
    response = await alex.post(f"{base}/confirm", json={"revision": seen["revision"]})
    assert response.json()["detail"] == "PLAN_CHANGED"


async def test_a_plan_finishing_after_the_week_was_confirmed_is_not_saved(held_solver):
    release, started = held_solver
    alex, bo, ids, base, week_id = await example_week()
    release.set()
    seen = (await alex.post(f"{base}/plan")).json()
    release.clear()
    generating = asyncio.create_task(alex.post(f"{base}/plan"))
    await until(lambda: len(started) == 2)
    assert (await alex.post(f"{base}/confirm", json={"revision": seen["revision"]})).status_code == 200
    release.set()
    assert (await generating).json()["detail"] == "WEEK_CHANGED"
    confirmed = (await alex.get(f"{base}/plan")).json()
    assert {(a["task_id"], a["weekday"], a["user_id"]) for a in confirmed["assignments"]} == \
        {(a["task_id"], a["weekday"], a["user_id"]) for a in seen["assignments"]}   # the confirmed plan is intact


async def test_free_time_saved_after_the_week_was_confirmed_is_refused():
    alex, bo, ids, base, week_id = await example_week()
    seen = (await alex.post(f"{base}/plan")).json()
    await alex.post(f"{base}/confirm", json={"revision": seen["revision"]})
    response = await bo.put(f"{base}/availability/me", json={"free_min": OTHER_FREE})
    assert response.status_code == 409
