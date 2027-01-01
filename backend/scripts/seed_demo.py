"""Demo data for trying the app (block 8 of the CA3 coding plan): three households with known accounts.

1. "Normal week" (Ana, Ben, Carla): four closed weeks before this one, with results that vary, and this week
   confirmed and partly ticked: the dashboard, closing, one week's results and the history can be tried at once.
2. "Overloaded week" (Alex, Bo): worked example 2 of CA2 as a draft week, ready to generate. Alex is away Monday
   to Wednesday, so the plan is overloaded and the admin can "Confirm anyway".
3. "Impossible week" (Cris, Dani): worked example 3 as a draft week. The weekly shop is pinned to Dani on
   Saturday, when Dani isn't available: no plan is possible, and the screen says why and how to fix it.

Every account has the password DEMO_PASSWORD. It is for these demo households only: never reuse it.

The data goes through the API (in-process, no server needed), so it follows the same rules as real use. Only
the start dates of the normal household's weeks are then set directly, to last Monday and this Monday.

Run from backend/, after `alembic upgrade head`, on the database in TFG_DATABASE_URL:
    python scripts/seed_demo.py            adds the demo households that aren't there yet (safe to run again)
    python scripts/seed_demo.py --reset    deletes the demo households and accounts, then adds them again
Other households in the database are never touched.
"""
import asyncio
import sys
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # run as a script from backend/

import httpx  # noqa: E402
from sqlalchemy import delete, select, update  # noqa: E402

from app.db import async_session_maker  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Assignment, Household, Membership, Task, User, Week  # noqa: E402
from app.services.task_templates import template  # noqa: E402

DEMO_PASSWORD = "demo-pass-123"

# household name -> members as (display name, email, share %, free minutes Monday..Sunday); the first is the admin
HOUSEHOLDS = {
    "Normal week": [
        ("Ana", "ana@example.com", 40, [90, 60, 60, 60, 90, 120, 120]),
        ("Ben", "ben@example.com", 35, [60, 90, 60, 90, 60, 60, 120]),
        ("Carla", "carla@example.com", 25, [60, 60, 90, 60, 60, 120, 60]),
    ],
    "Overloaded week": [  # worked example 2
        ("Alex", "alex@example.com", 60, [0, 0, 0, 60, 60, 120, 120]),
        ("Bo", "bo@example.com", 40, [30, 30, 30, 30, 30, 0, 120]),
    ],
    "Impossible week": [  # worked example 3
        ("Cris", "cris@example.com", 60, [60, 60, 60, 60, 60, 120, 120]),
        ("Dani", "dani@example.com", 40, [30, 30, 30, 30, 30, 0, 120]),
    ],
}
EMAILS = [email for members in HOUSEHOLDS.values() for _, email, _, _ in members]


def task(name, duration, frequency, days, pin=None):
    return {"name": name, "duration_min": duration, "frequency": frequency, "days": days, "pinned_user_id": pin}


def from_catalogue(key, days=None, pin=None):
    """A recommended task (U4) as it is in the catalogue: one source for the app and the demo data."""
    t = template(key)
    return task(t.name, t.duration_min, t.frequency.value, days or t.days, pin)


def example_tasks(shop_days, shop_pin=None):
    """The tasks of the CA2 worked examples (section 2.5.2): 420 minutes."""
    return [from_catalogue("cooking"), from_catalogue("dishes"), from_catalogue("laundry"),
            from_catalogue("weekly_shop", shop_days, shop_pin)]


def client() -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://localhost")


async def call(response_awaitable, expected):
    response = await response_awaitable
    if response.status_code != expected:
        raise RuntimeError(f"{response.request.method} {response.request.url.path}: "
                           f"{response.status_code} {response.text}")
    return response.json() if response.content else None


async def sign_up(name, email):
    c = client()
    await call(c.post("/api/auth/register", json={"email": email, "password": DEMO_PASSWORD, "display_name": name}), 201)
    await call(c.post("/api/auth/cookie/login", data={"username": email, "password": DEMO_PASSWORD}), 204)
    return c


async def create_household(name):
    """Sign up the members, create the household, join it and set the split. Returns clients and user ids."""
    members = HOUSEHOLDS[name]
    clients = [await sign_up(n, email) for n, email, _, _ in members]
    household = await call(clients[0].post("/api/households", json={"name": name}), 201)
    for c in clients[1:]:
        await call(c.post("/api/households/join", json={"code": household["join_code"]}), 200)
    ids = {m["display_name"]: m["user_id"]
           for m in (await call(clients[0].get("/api/households/me"), 200))["members"]}
    await call(clients[0].put("/api/households/me/split", json={"tolerance_pct": 5, "shares": [
        {"user_id": ids[n], "share_pct": share} for n, _, share, _ in members]}), 200)
    return clients, ids


async def draft_week(name, clients, tasks, copy_last=False):
    """Start the next week, add the tasks and everyone's free time. Returns the week's API path."""
    week = await call(clients[0].post("/api/weeks", json={"copy_last_week_tasks": copy_last}), 201)
    base = f"/api/weeks/{week['id']}"
    for t in tasks:
        await call(clients[0].post(f"{base}/tasks", json=t), 201)
    for c, (_, _, _, free) in zip(clients, HOUSEHOLDS[name]):
        await call(c.put(f"{base}/availability/me", json={"free_min": free}), 200)
    return base, week["id"]


async def plan_and_confirm(clients, base):
    plan = await call(clients[0].post(f"{base}/plan"), 200)
    if plan["status"] not in ("optimal", "feasible") or plan["overloaded"]:
        raise RuntimeError(f"the normal week should have a plan that fits: {plan['status']}")
    await call(clients[0].post(f"{base}/confirm", json={"accept_overload": False}), 200)
    return plan


async def tick(clients, ids, base, plan, ticked):
    """Each assignment for which ticked(assignment) is true is ticked by its own member."""
    by_user = {ids[name]: c for c, name in zip(clients, ids)}
    for a in plan["assignments"]:
        if ticked(a):
            await call(by_user[a["user_id"]].put(f"{base}/assignments/{a['id']}", json={"done": True}), 200)


async def set_dates(week_id, start, closed=False):
    """Move a week to another Monday, with its confirm / close / tick times to match."""
    confirmed_at = datetime.combine(start - timedelta(days=1), time(20), tzinfo=timezone.utc)
    values = {"start_date": start, "confirmed_at": confirmed_at, "plan_generated_at": confirmed_at}
    if closed:
        values["closed_at"] = datetime.combine(start + timedelta(days=7), time(10), tzinfo=timezone.utc)
    async with async_session_maker() as session:
        await session.execute(update(Week).where(Week.id == week_id).values(**values))
        assignments = (await session.scalars(
            select(Assignment).join(Task).where(Task.week_id == week_id, Assignment.done))).all()
        for a in assignments:
            a.done_at = datetime.combine(start + timedelta(days=a.weekday), time(19), tzinfo=timezone.utc)
        await session.commit()


async def normal_week(today):
    name = "Normal week"
    clients, ids = await create_household(name)
    tasks = example_tasks([5, 6]) + [from_catalogue("bathroom"), from_catalogue("bins")]
    this_monday = today - timedelta(days=today.weekday())

    # four closed weeks before this one, with results that vary (the Results page's trend and streaks, US26):
    # nearly everything, everything, the weekend missed, and last week most tasks
    past = [
        (4, lambda a: a["task_name"] != "Bathroom"),
        (3, lambda a: True),
        (2, lambda a: a["weekday"] < 5),
        (1, lambda a: a["task_name"] not in ("Bathroom",) and a["weekday"] != 2),
    ]
    for i, (weeks_ago, ticked) in enumerate(past):
        base, week_id = await draft_week(name, clients, tasks if i == 0 else [], copy_last=i > 0)
        plan = await plan_and_confirm(clients, base)
        await tick(clients, ids, base, plan, ticked)
        await call(clients[0].post(f"{base}/close"), 200)
        await set_dates(week_id, this_monday - timedelta(days=7 * weeks_ago), closed=True)

    # this week: same tasks, confirmed, ticked up to yesterday (or the first two tasks on a Monday)
    base, week_id = await draft_week(name, clients, [], copy_last=True)
    plan = await plan_and_confirm(clients, base)
    past = [a for a in plan["assignments"] if a["weekday"] < today.weekday()] or plan["assignments"][:2]
    await tick(clients, ids, base, plan, lambda a: a in past)
    await set_dates(week_id, this_monday)


async def overloaded_week():
    clients, _ids = await create_household("Overloaded week")
    await draft_week("Overloaded week", clients, example_tasks([5, 6]))


async def impossible_week():
    clients, ids = await create_household("Impossible week")
    await draft_week("Impossible week", clients, example_tasks([5], ids["Dani"]))


async def remove_demo_data():
    async with async_session_maker() as session:
        users = (await session.scalars(select(User).where(User.email.in_(EMAILS)))).all()
        user_ids = [u.id for u in users]
        household_ids = (await session.scalars(
            select(Membership.household_id).where(Membership.user_id.in_(user_ids)).distinct())).all()
        await session.execute(delete(Household).where(Household.id.in_(household_ids)))  # weeks, tasks… cascade
        await session.execute(delete(User).where(User.id.in_(user_ids)))
        await session.commit()


async def seed(reset=False, today=None):
    """Add the demo households that aren't there yet. Returns the names of the households added."""
    if reset:
        await remove_demo_data()
    async with async_session_maker() as session:
        existing = set((await session.scalars(select(User.email).where(User.email.in_(EMAILS)))).all())
    added = []
    for name, build in (("Normal week", lambda: normal_week(today or date.today())),
                        ("Overloaded week", overloaded_week), ("Impossible week", impossible_week)):
        admin_email = HOUSEHOLDS[name][0][1]
        if admin_email in existing:
            continue
        await build()
        added.append(name)
    return added


if __name__ == "__main__":
    from app.config import PRODUCTION
    if PRODUCTION:
        sys.exit("Not adding the demo households: their accounts are public and this is a production site "
                 "(TFG_PRODUCTION=true).")
    added = asyncio.run(seed(reset="--reset" in sys.argv))
    print(f"Demo households added: {', '.join(added)}" if added else "Demo households already there")
