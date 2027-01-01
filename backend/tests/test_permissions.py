"""Block 7 (CA3 coding plan): permissions sweep over every endpoint of the API (NF1, NF2).

Every endpoint is listed in ENDPOINTS with a valid request body, and called by:
- someone not logged in → 401
- someone logged in but in no household → 403 (except the endpoints that create or join one, and their own account)
- a member who isn't an admin → 403 ADMIN_ONLY on the admin actions
- an admin of **another** household, on this household's week, tasks, assignments and members → 404, and
  nothing of this household changes
A test fails if the API has an endpoint that isn't in ENDPOINTS, so a new endpoint can't skip the sweep.
"""
import pytest

from app.main import app
from conftest import client, example_week, household_with, signed_in, task

# (method, path, body). {week}, {task}, {assignment}, {user} are the victim household's ids.
SPLIT = {"tolerance_pct": 5, "shares": []}  # filled in with the caller's members where it matters
ENDPOINTS = [
    ("GET", "/api/households/me", None),
    ("POST", "/api/households", {"name": "Another"}),
    ("POST", "/api/households/join", {"code": "NOPE1234"}),
    ("PATCH", "/api/households/me/members/{user}", {"role": "admin"}),
    ("PUT", "/api/households/me/split", SPLIT),
    ("PATCH", "/api/households/me", {"name": "Renamed"}),
    ("POST", "/api/households/me/join-code", None),
    ("PUT", "/api/households/me/color", {"color_index": 3}),
    ("POST", "/api/households/me/leave", None),
    ("DELETE", "/api/households/me", {"confirm_name": "Nope"}),
    ("DELETE", "/api/households/me/members/{user}", None),
    ("GET", "/api/weeks", None),
    ("POST", "/api/weeks", {"copy_last_week_tasks": False}),
    ("GET", "/api/weeks/current", None),
    ("GET", "/api/weeks/history", None),
    ("GET", "/api/weeks/{week}", None),
    ("GET", "/api/weeks/{week}/setup", None),
    ("GET", "/api/weeks/{week}/availability", None),
    ("GET", "/api/weeks/{week}/availability/me", None),
    ("PUT", "/api/weeks/{week}/availability/me", {"free_min": [60] * 7}),
    ("POST", "/api/weeks/{week}/plan", None),
    ("GET", "/api/weeks/{week}/plan", None),
    ("POST", "/api/weeks/{week}/confirm", {"accept_overload": True}),
    ("PUT", "/api/weeks/{week}/assignments/{assignment}", {"done": True}),
    ("POST", "/api/weeks/{week}/close", None),
    ("GET", "/api/weeks/{week}/results", None),
    ("GET", "/api/weeks/{week}/tasks", None),
    ("POST", "/api/weeks/{week}/tasks", {"name": "Bins", "duration_min": 10, "frequency": "once", "days": [0]}),
    ("PUT", "/api/weeks/{week}/tasks/{task}", {"name": "Bins", "duration_min": 10, "frequency": "once", "days": [0]}),
    ("DELETE", "/api/weeks/{week}/tasks/{task}", None),
    ("GET", "/api/task-templates", None),
    ("GET", "/api/users/me", None),
    ("PATCH", "/api/users/me", {"display_name": "New name"}),
    ("GET", "/api/users/{user}", None),
    ("PATCH", "/api/users/{user}", {"display_name": "Hacked"}),
    ("DELETE", "/api/users/{user}", None),
]
PUBLIC = {("POST", "/api/auth/cookie/login"), ("POST", "/api/auth/register")}
# for someone in no household: creating or joining one, and their own account, are what they're allowed to do;
# GET /households/me answers null (the app shows the setup screen)
NO_HOUSEHOLD_ALLOWED = {("GET", "/api/households/me"), ("POST", "/api/households"), ("POST", "/api/households/join"),
                        ("GET", "/api/users/me"), ("PATCH", "/api/users/me")}
ADMIN_ONLY = {("PATCH", "/api/households/me/members/{user}"), ("PUT", "/api/households/me/split"),
              ("PATCH", "/api/households/me"), ("POST", "/api/households/me/join-code"), ("DELETE", "/api/households/me"),
              ("DELETE", "/api/households/me/members/{user}"),
              ("POST", "/api/weeks"), ("POST", "/api/weeks/{week}/plan"), ("POST", "/api/weeks/{week}/confirm"),
              ("POST", "/api/weeks/{week}/close"), ("POST", "/api/weeks/{week}/tasks"),
              ("PUT", "/api/weeks/{week}/tasks/{task}"), ("DELETE", "/api/weeks/{week}/tasks/{task}")}
# only for superusers (fastapi-users), which the app never creates
SUPERUSER_ONLY = {("GET", "/api/users/{user}"), ("PATCH", "/api/users/{user}"), ("DELETE", "/api/users/{user}")}


def as_template(path: str) -> str:
    for name, placeholder in (("week_id", "week"), ("task_id", "task"), ("assignment_id", "assignment"),
                              ("user_id", "user"), ("id", "user")):
        path = path.replace("{" + name + "}", "{" + placeholder + "}")
    return path


def test_every_endpoint_is_in_the_sweep():
    in_api = {(method.upper(), as_template(path))
              for path, operations in app.openapi()["paths"].items() for method in operations}
    listed = {(method, path) for method, path, _ in ENDPOINTS} | PUBLIC | {("POST", "/api/auth/cookie/logout")}
    assert in_api - listed == set(), "add the new endpoints to ENDPOINTS"
    assert listed - in_api == set()


async def call(c, method, path, body, ids):
    url = path.format(**ids)
    return await c.request(method, url, json=body) if body is not None else await c.request(method, url)


async def victim_household():
    """Alex (admin) and Bo, with a confirmed week: tasks, a saved plan and assignments to aim at."""
    alex, bo, ids, base, week_id = await example_week()
    plan = (await alex.post(f"{base}/plan")).json()
    assert (await alex.post(f"{base}/confirm")).status_code == 200
    tasks = (await alex.get(f"{base}/tasks")).json()
    targets = {"week": week_id, "task": tasks[0]["id"], "assignment": plan["assignments"][0]["id"],
               "user": ids["Bo"]}
    return alex, bo, base, targets


async def snapshot(alex, base):
    """Everything of the victim household an outsider could try to change."""
    return [(await alex.get(path)).json() for path in
            ("/api/households/me", base, f"{base}/tasks", f"{base}/plan", "/api/users/me")]


async def test_not_logged_in_gets_401_everywhere():
    _alex, _bo, _base, ids = await victim_household()
    anonymous = client()
    for method, path, body in ENDPOINTS + [("POST", "/api/auth/cookie/logout", None)]:
        response = await call(anonymous, method, path, body, ids)
        assert response.status_code == 401, (method, path, response.status_code)


async def test_someone_in_no_household_gets_403():
    _alex, _bo, _base, ids = await victim_household()
    assert (await (await signed_in("new@example.com")).get("/api/households/me")).json() is None
    for i, (method, path, body) in enumerate(ENDPOINTS):
        if (method, path) in NO_HOUSEHOLD_ALLOWED:
            continue
        nobody = await signed_in(f"nobody{i}@example.com")  # a fresh one each time
        response = await call(nobody, method, path, body, ids)
        assert response.status_code == 403, (method, path, response.status_code)
        if (method, path) not in SUPERUSER_ONLY:
            assert response.json() == {"detail": "NOT_IN_HOUSEHOLD"}, (method, path)


async def test_a_member_cant_do_admin_actions():
    alex, bo, base, ids = await victim_household()
    before = await snapshot(alex, base)
    for method, path, body in ENDPOINTS:
        if (method, path) in ADMIN_ONLY:
            response = await call(bo, method, path, body, ids)
            assert response.status_code == 403 and response.json() == {"detail": "ADMIN_ONLY"}, (method, path)
    assert await snapshot(alex, base) == before


async def test_another_households_admin_cant_reach_anything():
    alex, _bo, base, ids = await victim_household()
    before = await snapshot(alex, base)
    (bea,), _ = await household_with("Bea")             # admin of her own household, with her own week
    await bea.post("/api/weeks")
    for method, path, body in ENDPOINTS:
        if not any(p in path for p in ("{week}", "{task}", "{assignment}", "{user}")):
            continue                                     # acts on her own household or account only
        response = await call(bea, method, path, body, ids)
        expected = 403 if (method, path) in SUPERUSER_ONLY else 404
        assert response.status_code == expected, (method, path, response.status_code, response.text)
    assert await snapshot(alex, base) == before          # nothing of Alex's household changed


async def test_lists_only_show_your_own_household():
    _alex, _bo, base, ids = await victim_household()
    (bea,), _ = await household_with("Bea")
    await bea.post("/api/weeks")
    weeks = (await bea.get("/api/weeks")).json()
    assert ids["week"] not in [w["id"] for w in weeks] and len(weeks) == 1
    assert (await bea.get("/api/weeks/current")).json()["id"] != ids["week"]
    members = (await bea.get("/api/households/me")).json()["members"]
    assert [m["display_name"] for m in members] == ["Bea"]


async def test_nobody_makes_themselves_superuser():
    _alex, bo, _base, ids = await victim_household()
    response = await bo.patch("/api/users/me", json={"is_superuser": True, "is_active": True})
    assert response.status_code == 200 and response.json()["is_superuser"] is False
    assert (await bo.get(f"/api/users/{ids['user']}")).status_code == 403  # still not a superuser


async def test_a_join_code_is_only_shown_to_admins():
    alex, bo, _base, _ids = await victim_household()
    assert (await alex.get("/api/households/me")).json()["join_code"]
    assert (await bo.get("/api/households/me")).json()["join_code"] is None


@pytest.mark.parametrize("method,path,body", [e for e in ENDPOINTS if "{task}" in e[1]])
async def test_a_task_of_another_week_is_not_found(method, path, body):
    """The task id is real, but belongs to another household's week: same 404 as a missing task (NF1)."""
    _alex, _bo, _base, ids = await victim_household()
    (bea,), _ = await household_with("Bea")
    own_week = (await bea.post("/api/weeks")).json()["id"]
    await bea.post(f"/api/weeks/{own_week}/tasks", json=task("Own", 10, "once", [0]))
    response = await call(bea, method, path, body, {**ids, "week": own_week})
    assert response.status_code == 404 and response.json() == {"detail": "TASK_NOT_FOUND"}
