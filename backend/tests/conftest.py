"""Test setup: each test gets an empty temporary SQLite database. Also the helpers the API tests share."""
import os
import tempfile
from pathlib import Path

# Must be set before the app is imported.
_tmp = Path(tempfile.mkdtemp(prefix="tfg-tests-"))
os.environ["TFG_DATABASE_URL"] = f"sqlite+aiosqlite:///{_tmp / 'test.db'}"
os.environ["TFG_COOKIE_SECURE"] = "false"
os.environ["TFG_SOLVER_WORKERS"] = "2"  # small machines: less memory

import httpx  # noqa: E402
import pytest_asyncio  # noqa: E402
from sqlalchemy import select, update  # noqa: E402

from app.db import async_session_maker, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Assignment, Base, Week  # noqa: E402

ALL = [0, 1, 2, 3, 4, 5, 6]
# The household of CA2 section 2.5.2
A_FREE = [60, 60, 60, 60, 60, 120, 120]
B_FREE = [30, 30, 30, 30, 30, 0, 120]      # Bo unavailable on Saturday
A_AWAY = [0, 0, 0, 60, 60, 120, 120]       # Alex away Monday to Wednesday


@pytest_asyncio.fixture(autouse=True)
async def clean_database():
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
        await connection.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


def client() -> httpx.AsyncClient:
    """A browser-like client: it keeps its own auth cookie."""
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://example.com")


async def signed_in(email: str, name: str = "Someone") -> httpx.AsyncClient:
    c = client()
    response = await c.post("/api/auth/register", json={"email": email, "password": "correct-horse", "display_name": name})
    assert response.status_code == 201, response.text
    response = await c.post("/api/auth/cookie/login", data={"username": email, "password": "correct-horse"})
    assert response.status_code == 204, response.text
    return c


async def create_household(c: httpx.AsyncClient, name: str = "Home") -> dict:
    response = await c.post("/api/households", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()


async def household_with(*names: str) -> tuple[list[httpx.AsyncClient], dict]:
    """The first person creates the household (admin), the others join it. Returns their clients, in the order
    given, and their user ids by name."""
    clients = [await signed_in(f"{name.lower()}@example.com", name) for name in names]
    created = await create_household(clients[0])
    for c in clients[1:]:
        assert (await c.post("/api/households/join", json={"code": created["join_code"]})).status_code == 200
    members = (await clients[0].get("/api/households/me")).json()["members"]
    return clients, {m["display_name"]: m["user_id"] for m in members}


def task(name="Cooking", duration=30, frequency="each_day", days=ALL, pin=None) -> dict:
    return {"name": name, "duration_min": duration, "frequency": frequency, "days": days, "pinned_user_id": pin}


async def set_status(week_id: int, status) -> None:
    """Change a week's status directly, to test what each status allows."""
    async with async_session_maker() as session:
        await session.execute(update(Week).where(Week.id == week_id).values(status=status))
        await session.commit()


async def example_week(a_free=A_FREE, b_free=B_FREE, shop_days=(5, 6), shop_pin=None):
    """The household of section 2.5.2: Alex 60 %, Bo 40 %, ± 5; cooking, dishes, laundry, weekly shop (420 min).
    Returns Alex's and Bo's clients, their ids, the week's API path and its id."""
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


async def saved_assignments(week_id: int):
    """The week and every saved assignment, read from the database."""
    async with async_session_maker() as session:
        week = await session.get(Week, week_id)
        rows = (await session.scalars(select(Assignment))).all()
        return week, rows
