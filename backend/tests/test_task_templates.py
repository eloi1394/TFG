"""UI block U4: the recommended tasks. The catalogue loads, every entry is a valid task, and one added through the
API becomes an ordinary task of the week."""
from app.models import Frequency
from app.services.task_templates import template, templates
from conftest import household_with


def test_every_entry_is_a_valid_task_with_a_unique_key_and_name():
    entries = templates()
    assert len(entries) >= 10
    assert len({t.key for t in entries}) == len(entries)
    assert len({t.name.lower() for t in entries}) == len(entries)    # the page matches them by name
    for t in entries:
        assert 1 <= t.duration_min <= 120 and t.duration_min % 5 == 0, t.key
        assert t.pinned_user_id is None, t.key


def test_the_worked_example_tasks_keep_their_ca2_values():
    """The demo data's worked examples come from the catalogue: 420 minutes (CA2 section 2.5.2)."""
    week = [template(k) for k in ("cooking", "dishes", "laundry", "weekly_shop")]
    minutes = sum(t.duration_min * (len(t.days) if t.frequency == Frequency.each_day else 1) for t in week)
    assert minutes == 420


def test_the_starter_set_is_a_typical_week():
    starter = [t for t in templates() if t.starter]
    assert {t.key for t in starter} >= {"cooking", "dishes", "laundry", "weekly_shop", "bathroom"}
    assert any(not t.starter for t in templates())                   # some left to recommend afterwards


async def test_members_read_the_catalogue_as_the_app_serves_it():
    (_alex, bo), _ = await household_with("Alex", "Bo")
    served = (await bo.get("/api/task-templates")).json()
    assert [t["key"] for t in served] == [t.key for t in templates()]
    assert served[0] == {"key": "cooking", "name": "Cooking", "duration_min": 30, "frequency": "each_day",
                         "days": [0, 1, 2, 3, 4, 5, 6], "pinned_user_id": None, "starter": True}


async def test_a_recommended_task_is_added_as_an_ordinary_task():
    (alex,), _ = await household_with("Alex")
    week = (await alex.post("/api/weeks")).json()
    shop = (await alex.get("/api/task-templates")).json()[3]
    body = {k: shop[k] for k in ("name", "duration_min", "frequency", "days", "pinned_user_id")}
    created = await alex.post(f"/api/weeks/{week['id']}/tasks", json=body)
    assert created.status_code == 201
    assert (created.json()["name"], created.json()["minutes_per_week"]) == ("Weekly shop", 60)
