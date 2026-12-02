"""Test setup: each test gets an empty temporary SQLite database."""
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

from app.db import engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base  # noqa: E402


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
