"""Prototype flow: sign up, log in, create a household, join it with its code (US1-US3, UC2)."""
import pytest

from app.config import FRONTEND_DIST
from conftest import client, signed_in


async def create_household(c, name="Home"):
    response = await c.post("/api/households", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()


@pytest.mark.skipif(not FRONTEND_DIST.is_dir(), reason="frontend not built")
async def test_unknown_api_path_is_404_but_app_pages_serve_the_spa():
    c = client()
    assert (await c.get("/api/nope")).status_code == 404
    page = await c.get("/household/setup")
    assert page.status_code == 200 and "text/html" in page.headers["content-type"]


async def test_login_cookie_is_http_only():
    c = client()
    await c.post("/api/auth/register", json={"email": "a@example.com", "password": "correct-horse", "display_name": "A"})
    response = await c.post("/api/auth/cookie/login", data={"username": "a@example.com", "password": "correct-horse"})
    assert response.status_code == 204
    assert "httponly" in response.headers["set-cookie"].lower()
    me = await c.get("/api/users/me")
    assert me.json()["display_name"] == "A"


async def test_wrong_password_is_rejected():
    c = await signed_in("a@example.com")
    response = await client().post("/api/auth/cookie/login", data={"username": "a@example.com", "password": "wrong-password"})
    assert response.status_code == 400
    await c.aclose()


async def test_short_password_is_rejected():
    response = await client().post("/api/auth/register", json={"email": "a@example.com", "password": "short", "display_name": "A"})
    assert response.status_code == 400


async def test_registration_cannot_create_a_superuser():
    c = client()
    response = await c.post("/api/auth/register", json={
        "email": "a@example.com", "password": "correct-horse", "display_name": "A", "is_superuser": True})
    assert response.status_code == 201
    assert response.json()["is_superuser"] is False


async def test_household_requires_login():
    assert (await client().get("/api/households/me")).status_code == 401
    assert (await client().post("/api/households", json={"name": "Home"})).status_code == 401


async def test_new_user_has_no_household():
    c = await signed_in("a@example.com")
    response = await c.get("/api/households/me")
    assert response.status_code == 200 and response.json() is None


async def test_creator_becomes_admin_and_sees_the_code():
    c = await signed_in("a@example.com", "Alex")
    household = await create_household(c)
    assert household["my_role"] == "admin"
    assert len(household["join_code"]) == 8
    assert [(m["display_name"], m["role"]) for m in household["members"]] == [("Alex", "admin")]


async def test_partner_joins_with_the_code_as_member():
    admin = await signed_in("a@example.com", "Alex")
    code = (await create_household(admin))["join_code"]
    partner = await signed_in("b@example.com", "Sam")
    response = await partner.post("/api/households/join", json={"code": code.lower()})
    assert response.status_code == 200, response.text
    joined = response.json()
    assert joined["my_role"] == "member"
    assert joined["join_code"] is None  # the code is only sent to admins
    assert [m["display_name"] for m in joined["members"]] == ["Alex", "Sam"]
    # the admin sees the new member too
    assert len((await admin.get("/api/households/me")).json()["members"]) == 2


async def test_household_name_is_trimmed_and_cannot_be_blank():
    c = await signed_in("a@example.com")
    assert (await c.post("/api/households", json={"name": "   "})).status_code == 422
    assert (await create_household(c, "  Home  "))["name"] == "Home"


async def test_wrong_code_is_rejected():
    c = await signed_in("a@example.com")
    response = await c.post("/api/households/join", json={"code": "NOPE1234"})
    assert response.status_code == 404
    assert response.json()["detail"] == "INVALID_JOIN_CODE"


async def test_one_household_per_account():
    a = await signed_in("a@example.com")
    code = (await create_household(a))["join_code"]
    assert (await a.post("/api/households", json={"name": "Second"})).status_code == 409
    assert (await a.post("/api/households/join", json={"code": code})).status_code == 409


async def test_households_are_isolated():
    a = await signed_in("a@example.com", "Alex")
    b = await signed_in("b@example.com", "Sam")
    await create_household(a, "Home A")
    await create_household(b, "Home B")
    seen = (await b.get("/api/households/me")).json()
    assert seen["name"] == "Home B"
    assert [m["display_name"] for m in seen["members"]] == ["Sam"]
