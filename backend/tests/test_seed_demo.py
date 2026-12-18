"""Block 8 (CA3 coding plan): the demo data script runs twice without errors, and every demo week gives the
expected outcome: a normal week with results, an overloaded plan, an impossible week."""
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from conftest import client, signed_in  # noqa: E402
from seed_demo import DEMO_PASSWORD, seed  # noqa: E402

WEDNESDAY = date(2026, 12, 9)


async def demo(email):
    c = client()
    response = await c.post("/api/auth/cookie/login", data={"username": email, "password": DEMO_PASSWORD})
    assert response.status_code == 204
    return c


async def test_seeding_twice_adds_nothing_the_second_time():
    assert await seed(today=WEDNESDAY) == ["Normal week", "Overloaded week", "Impossible week"]
    ana = await demo("ana@example.com")
    weeks = (await ana.get("/api/weeks")).json()
    assert await seed(today=WEDNESDAY) == []
    assert (await ana.get("/api/weeks")).json() == weeks
    assert len((await ana.get("/api/households/me")).json()["members"]) == 3


async def test_reset_seeds_again_and_leaves_other_households_alone():
    await seed(today=WEDNESDAY)
    other = await signed_in("someone@example.com", "Someone")
    await other.post("/api/households", json={"name": "Not a demo"})
    assert await seed(reset=True, today=WEDNESDAY) == ["Normal week", "Overloaded week", "Impossible week"]
    assert (await other.get("/api/households/me")).json()["name"] == "Not a demo"
    assert (await (await demo("bo@example.com")).get("/api/households/me")).json()["name"] == "Overloaded week"


async def test_normal_week_has_closed_weeks_with_results_and_a_running_one():
    await seed(today=WEDNESDAY)
    ana = await demo("ana@example.com")
    monday = WEDNESDAY - timedelta(days=2)
    *older, last, current = sorted((await ana.get("/api/weeks")).json(), key=lambda w: w["start_date"])
    assert (last["start_date"], last["status"]) == (str(monday - timedelta(days=7)), "closed")
    assert [w["status"] for w in older] == ["closed"] * 3
    assert (current["start_date"], current["status"]) == (str(monday), "confirmed")

    results = (await ana.get(f"/api/weeks/{last['id']}/results")).json()
    assert 0 < results["tasks_done"] < results["tasks_planned"] and results["missed"]
    assert results["overloaded"] is False
    plan = (await ana.get(f"/api/weeks/{current['id']}/plan")).json()
    done = [a for a in plan["assignments"] if a["done"]]
    assert done and all(a["weekday"] < 2 for a in done)              # ticked up to yesterday (Tuesday)
    assert all(a["done"] for a in plan["assignments"] if a["weekday"] < 2)

    history = (await ana.get("/api/weeks/history")).json()             # the history has a trend to show (US26)
    assert history["streaks"]["weeks_in_a_row"] == 4
    completions = [w["completion_pct"] for w in history["weeks"]]
    assert len(set(completions)) == 4 and 100.0 in completions


async def test_overloaded_week_gives_an_overloaded_plan():
    await seed(today=WEDNESDAY)
    alex = await demo("alex@example.com")
    week = (await alex.get("/api/weeks/current")).json()
    assert week["status"] == "draft"
    plan = (await alex.post(f"/api/weeks/{week['id']}/plan")).json()
    assert plan["status"] in ("optimal", "feasible") and plan["overloaded"] is True


async def test_impossible_week_gives_no_plan_and_says_why():
    await seed(today=WEDNESDAY)
    cris = await demo("cris@example.com")
    week = (await cris.get("/api/weeks/current")).json()
    plan = (await cris.post(f"/api/weeks/{week['id']}/plan")).json()
    assert plan["status"] == "infeasible"
    assert any("Dani" in p["message"] and "Saturday" in p["message"] for p in plan["problems"]), plan["problems"]
