"""Block 3 (CA3 coding plan): the week's tasks (US8, US9) and repeating last week's (US10)."""
import pytest
from sqlalchemy import update

from app.db import async_session_maker
from app.models import Week, WeekStatus
from conftest import signed_in

ALL_DAYS = [0, 1, 2, 3, 4, 5, 6]


async def household_with(*names):
    clients = [await signed_in(f"{name.lower()}@example.com", name) for name in names]
    created = (await clients[0].post("/api/households", json={"name": "Home"})).json()
    for c in clients[1:]:
        assert (await c.post("/api/households/join", json={"code": created["join_code"]})).status_code == 200
    members = (await clients[0].get("/api/households/me")).json()["members"]
    return clients, {m["display_name"]: m["user_id"] for m in members}


async def set_status(week_id, status):
    async with async_session_maker() as session:
        await session.execute(update(Week).where(Week.id == week_id).values(status=status))
        await session.commit()


def task(name="Cooking", duration=30, frequency="each_day", days=ALL_DAYS, pin=None):
    return {"name": name, "duration_min": duration, "frequency": frequency, "days": days, "pinned_user_id": pin}


async def week_with_admin(*others):
    clients, ids = await household_with("Alex", *others)
    week = (await clients[0].post("/api/weeks")).json()
    return clients, ids, f"/api/weeks/{week['id']}/tasks", week


# --- create, read, edit, delete (US8, US9) ---

async def test_admin_creates_a_task_and_every_member_sees_it():
    (alex, sam), ids, url, _ = await week_with_admin("Sam")
    response = await alex.post(url, json=task("Shop", 60, "once", [6, 5], pin=ids["Sam"]))
    assert response.status_code == 201, response.text
    created = response.json()
    assert created["days"] == [5, 6]                        # sorted
    assert created["minutes_per_week"] == 60                # once: one occurrence
    assert created["pinned_user_id"] == ids["Sam"]
    assert (await sam.get(url)).json() == [created]


async def test_each_day_task_counts_once_per_allowed_day():
    (alex,), _, url, week = await week_with_admin()
    created = (await alex.post(url, json=task("Dishes", 15, "each_day", [0, 1, 2]))).json()
    assert created["minutes_per_week"] == 45
    setup = (await alex.get(f"/api/weeks/{week['id']}/setup")).json()
    assert (setup["task_count"], setup["task_min"]) == (1, 45)


async def test_admin_edits_and_deletes_a_task():
    (alex,), ids, url, _ = await week_with_admin()
    task_id = (await alex.post(url, json=task())).json()["id"]
    edited = await alex.put(f"{url}/{task_id}", json=task("Cooking dinner", 45, "once", [4], pin=ids["Alex"]))
    assert edited.status_code == 200
    assert {k: edited.json()[k] for k in ("name", "duration_min", "frequency", "days")} == \
        {"name": "Cooking dinner", "duration_min": 45, "frequency": "once", "days": [4]}
    assert (await alex.delete(f"{url}/{task_id}")).status_code == 204
    assert (await alex.get(url)).json() == []


async def test_members_cannot_change_tasks():
    (alex, sam), _, url, _ = await week_with_admin("Sam")
    task_id = (await alex.post(url, json=task())).json()["id"]
    for response in (await sam.post(url, json=task()),
                     await sam.put(f"{url}/{task_id}", json=task()),
                     await sam.delete(f"{url}/{task_id}")):
        assert response.status_code == 403 and response.json() == {"detail": "ADMIN_ONLY"}


@pytest.mark.parametrize("body", [
    task(name=""), task(name="   "), task(name="x" * 61),
    task(duration=0), task(duration=1441),
    task(frequency="weekly"),
    task(days=[]), task(days=[7]), task(days=[-1]), task(days=[1, 1]),
])
async def test_invalid_tasks_are_rejected(body):
    (alex,), _, url, _ = await week_with_admin()
    assert (await alex.post(url, json=body)).status_code == 422


async def test_a_task_can_only_be_pinned_to_someone_in_the_week():
    (alex,), _, url, _ = await week_with_admin()
    (_bea,), other_ids = await household_with("Bea")
    response = await alex.post(url, json=task(pin=other_ids["Bea"]))
    assert response.status_code == 409 and response.json() == {"detail": "PINNED_MEMBER_NOT_IN_WEEK"}


@pytest.mark.parametrize("status, code", [(WeekStatus.confirmed, "WEEK_NOT_DRAFT"), (WeekStatus.closed, "WEEK_CLOSED")])
async def test_tasks_only_change_in_a_draft_week(status, code):
    (alex,), _, url, week = await week_with_admin()
    task_id = (await alex.post(url, json=task())).json()["id"]
    await set_status(week["id"], status)
    for response in (await alex.post(url, json=task()),
                     await alex.put(f"{url}/{task_id}", json=task()),
                     await alex.delete(f"{url}/{task_id}")):
        assert response.status_code == 409 and response.json() == {"detail": code}
    assert len((await alex.get(url)).json()) == 1  # still readable


async def test_a_task_of_another_week_or_household_is_not_found():
    (alex,), _, url, _ = await week_with_admin()
    task_id = (await alex.post(url, json=task())).json()["id"]
    (bea,), _ = await household_with("Bea")
    bea_week = (await bea.post("/api/weeks")).json()
    bea_url = f"/api/weeks/{bea_week['id']}/tasks"
    # Bea uses her own week's address with Alex's task id: not found
    assert (await bea.put(f"{bea_url}/{task_id}", json=task())).json() == {"detail": "TASK_NOT_FOUND"}
    assert (await bea.delete(f"{bea_url}/{task_id}")).status_code == 404
    # and Alex's week address gives the usual 404 for another household's week
    assert (await bea.get(url)).json() == {"detail": "WEEK_NOT_FOUND"}


# --- repeating last week's tasks (US10) ---

async def test_starting_a_week_can_repeat_last_weeks_tasks():
    (alex, _sam), ids, url, week = await week_with_admin("Sam")
    first = (await alex.post(url, json=task("Cooking", 30, "each_day", ALL_DAYS))).json()
    second = (await alex.post(url, json=task("Shop", 60, "once", [5, 6], pin=ids["Sam"]))).json()
    await set_status(week["id"], WeekStatus.closed)

    new_week = (await alex.post("/api/weeks", json={"copy_last_week_tasks": True})).json()
    copies = (await alex.get(f"/api/weeks/{new_week['id']}/tasks")).json()
    fields = ("name", "duration_min", "frequency", "days", "pinned_user_id", "minutes_per_week")
    assert [{k: c[k] for k in fields} for c in copies] == [{k: o[k] for k in fields} for o in (first, second)]
    assert [c["copied_from_id"] for c in copies] == [first["id"], second["id"]]
    assert {c["id"] for c in copies}.isdisjoint({first["id"], second["id"]})  # new rows, the old week is untouched


async def test_starting_empty_or_without_a_previous_week_has_no_tasks():
    (alex,), _, url, week = await week_with_admin()
    assert (await alex.get(url)).json() == []          # the very first week, nothing to copy
    await alex.post(url, json=task())
    await set_status(week["id"], WeekStatus.closed)
    empty = (await alex.post("/api/weeks", json={"copy_last_week_tasks": False})).json()
    assert (await alex.get(f"/api/weeks/{empty['id']}/tasks")).json() == []


async def test_first_week_with_copy_asked_has_no_tasks():
    (alex,), _ = await household_with("Alex")
    week = (await alex.post("/api/weeks", json={"copy_last_week_tasks": True})).json()
    assert week["status"] == "draft"
    assert (await alex.get(f"/api/weeks/{week['id']}/tasks")).json() == []


async def test_weeks_are_listed_newest_first():
    (alex,), _, _, first = await week_with_admin()
    await set_status(first["id"], WeekStatus.closed)
    second = (await alex.post("/api/weeks")).json()
    assert [w["id"] for w in (await alex.get("/api/weeks")).json()] == [second["id"], first["id"]]
