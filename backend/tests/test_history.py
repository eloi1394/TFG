"""UI block U7 (US26): past weeks' results and the light progress (streaks).

The streaks are a plain function, tested with hand-made dates; the endpoint with two real weeks run through the
API (pinned tasks, so the plan is known in advance)."""
from datetime import date, timedelta

from sqlalchemy import update

from app.db import async_session_maker
from app.models import Week
from app.services.history import MOSTLY_DONE_PCT, streaks
from conftest import household_with, task

MON = date(2026, 12, 14)


def weeks_back(*completions):
    """Closed weeks one after another, newest first, with these completion %."""
    return [(MON - timedelta(days=7 * i), c) for i, c in enumerate(completions)]


# --- streaks, by hand

def test_streaks_count_back_from_the_newest_week():
    s = streaks(weeks_back(90, 85, 60, 100))
    assert (s.weeks_in_a_row, s.weeks_mostly_done, s.mostly_done_pct) == (4, 2, MOSTLY_DONE_PCT)


def test_a_missing_week_ends_the_run():
    weeks = [(MON, 90), (MON - timedelta(days=7), 90), (MON - timedelta(days=21), 90)]  # the week of 30 Nov missing
    assert streaks(weeks).weeks_in_a_row == 2
    assert streaks(weeks).weeks_mostly_done == 3     # "mostly done" counts closed weeks, gap or not


def test_exactly_the_threshold_counts_and_nothing_planned_doesnt():
    assert streaks(weeks_back(MOSTLY_DONE_PCT, 79.9)).weeks_mostly_done == 1
    assert streaks(weeks_back(None, 100)).weeks_mostly_done == 0


def test_no_closed_weeks():
    s = streaks([])
    assert (s.weeks_in_a_row, s.weeks_mostly_done) == (0, 0)


# --- the endpoint

async def run_week(alex, bo, ids, tick=()):
    """Starts a week (Alex 60 min Cooking on Monday, Bo 60 min Shop on Saturday, both pinned), confirms it, ticks
    the tasks named in `tick` and closes it. Returns the week id."""
    week = (await alex.post("/api/weeks")).json()
    base = f"/api/weeks/{week['id']}"
    for t in (task("Cooking", 60, "once", [0], ids["Alex"]), task("Shop", 60, "once", [5], ids["Bo"])):
        assert (await alex.post(f"{base}/tasks", json=t)).status_code == 201
    for c in (alex, bo):
        await c.put(f"{base}/availability/me", json={"free_min": [120] * 7})
    plan = (await alex.post(f"{base}/plan")).json()
    assert (await alex.post(f"{base}/confirm")).status_code == 200
    for a in plan["assignments"]:
        if a["task_name"] in tick:
            who = alex if a["display_name"] == "Alex" else bo
            assert (await who.put(f"{base}/assignments/{a['id']}", json={"done": True})).status_code == 200
    assert (await alex.post(f"{base}/close")).status_code == 200
    return week["id"]


async def split_household():
    (alex, bo), ids = await household_with("Alex", "Bo")
    await alex.put("/api/households/me/split", json={"tolerance_pct": 5, "shares": [
        {"user_id": ids["Alex"], "share_pct": 50}, {"user_id": ids["Bo"], "share_pct": 50}]})
    return alex, bo, ids


async def test_history_lists_closed_weeks_newest_first_with_their_summary():
    alex, bo, ids = await split_household()
    first = await run_week(alex, bo, ids, tick=("Cooking", "Shop"))  # all done, 50 / 50: split held
    second = await run_week(alex, bo, ids, tick=("Cooking",))        # half done, all by Alex: split not held
    await alex.post("/api/weeks")                                     # an open week isn't history

    history = (await bo.get("/api/weeks/history")).json()            # every member reads it
    assert [w["week_id"] for w in history["weeks"]] == [second, first]
    newest, oldest = history["weeks"]
    assert (newest["tasks_done"], newest["tasks_planned"], newest["completion_pct"]) == (1, 2, 50.0)
    assert newest["split_held"] is False
    assert {m["display_name"]: m["drift_pct"] for m in newest["members"]} == {"Alex": 50.0, "Bo": -50.0}
    assert (oldest["completion_pct"], oldest["split_held"], oldest["overloaded"]) == (100.0, True, False)
    assert history["streaks"] == {"weeks_in_a_row": 2, "weeks_mostly_done": 0, "mostly_done_pct": MOSTLY_DONE_PCT}


async def test_a_week_with_nothing_done_has_no_split_verdict():
    alex, bo, ids = await split_household()
    await run_week(alex, bo, ids)
    week = (await alex.get("/api/weeks/history")).json()["weeks"][0]
    assert week["completion_pct"] == 0.0 and week["split_held"] is None


async def test_a_gap_between_weeks_ends_the_run():
    alex, bo, ids = await split_household()
    first = await run_week(alex, bo, ids, tick=("Cooking", "Shop"))
    async with async_session_maker() as session:                      # the first week was three weeks earlier
        old = (await session.get(Week, first)).start_date - timedelta(days=14)
        await session.execute(update(Week).where(Week.id == first).values(start_date=old))
        await session.commit()
    await run_week(alex, bo, ids, tick=("Cooking", "Shop"))
    assert (await alex.get("/api/weeks/history")).json()["streaks"]["weeks_in_a_row"] == 1


async def test_history_stays_in_the_household():
    alex, bo, ids = await split_household()
    await run_week(alex, bo, ids, tick=("Cooking",))
    (bea,), _ = await household_with("Bea")
    assert (await bea.get("/api/weeks/history")).json() == {
        "weeks": [], "streaks": {"weeks_in_a_row": 0, "weeks_mostly_done": 0, "mostly_done_pct": MOSTLY_DONE_PCT}}
