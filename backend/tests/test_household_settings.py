"""Block 1 (CA3 coding plan): admins manage roles and the agreed split (US4, US7)."""
import pytest

from conftest import signed_in


async def household_with(*names):
    """The first person creates the household (admin), the others join it. Returns their clients and ids."""
    clients = [await signed_in(f"{name.lower()}@example.com", name) for name in names]
    created = (await clients[0].post("/api/households", json={"name": "Home"})).json()
    for c in clients[1:]:
        assert (await c.post("/api/households/join", json={"code": created["join_code"]})).status_code == 200
    members = (await clients[0].get("/api/households/me")).json()["members"]
    ids = {m["display_name"]: m["user_id"] for m in members}
    return clients, ids


def split(ids, tolerance=5, **shares):
    return {"tolerance_pct": tolerance, "shares": [{"user_id": ids[n], "share_pct": s} for n, s in shares.items()]}


def roles(household):
    return {m["display_name"]: m["role"] for m in household["members"]}


# --- roles (US4) ---

async def test_admin_makes_a_member_admin_and_back():
    (alex, sam), ids = await household_with("Alex", "Sam")
    response = await alex.patch(f"/api/households/me/members/{ids['Sam']}", json={"role": "admin"})
    assert response.status_code == 200 and roles(response.json()) == {"Alex": "admin", "Sam": "admin"}
    # Sam now has admin rights: sees the join code
    assert (await sam.get("/api/households/me")).json()["join_code"] is not None
    response = await alex.patch(f"/api/households/me/members/{ids['Sam']}", json={"role": "member"})
    assert roles(response.json()) == {"Alex": "admin", "Sam": "member"}


async def test_a_member_cannot_change_roles():
    (alex, sam), ids = await household_with("Alex", "Sam")
    response = await sam.patch(f"/api/households/me/members/{ids['Sam']}", json={"role": "admin"})
    assert response.status_code == 403 and response.json() == {"detail": "ADMIN_ONLY"}


async def test_the_last_admin_cannot_stop_being_admin():
    (alex, sam), ids = await household_with("Alex", "Sam")
    response = await alex.patch(f"/api/households/me/members/{ids['Alex']}", json={"role": "member"})
    assert response.status_code == 409 and response.json() == {"detail": "LAST_ADMIN"}


async def test_an_admin_can_step_down_when_another_admin_remains():
    (alex, sam), ids = await household_with("Alex", "Sam")
    await alex.patch(f"/api/households/me/members/{ids['Sam']}", json={"role": "admin"})
    response = await alex.patch(f"/api/households/me/members/{ids['Alex']}", json={"role": "member"})
    assert response.status_code == 200
    assert roles(response.json()) == {"Alex": "member", "Sam": "admin"}
    assert response.json()["join_code"] is None  # the response is from Alex's point of view, now a member


async def test_another_households_member_cannot_be_changed():
    (alex,), _ = await household_with("Alex")
    (_bea,), other_ids = await household_with("Bea")
    response = await alex.patch(f"/api/households/me/members/{other_ids['Bea']}", json={"role": "member"})
    assert response.status_code == 404 and response.json() == {"detail": "MEMBER_NOT_FOUND"}


async def test_an_invalid_role_is_rejected():
    (alex,), ids = await household_with("Alex")
    response = await alex.patch(f"/api/households/me/members/{ids['Alex']}", json={"role": "owner"})
    assert response.status_code == 422


# --- agreed split (US7) ---

async def test_admin_sets_the_split_and_everyone_sees_it():
    (alex, sam), ids = await household_with("Alex", "Sam")
    response = await alex.put("/api/households/me/split", json=split(ids, tolerance=10, Alex=60, Sam=40))
    assert response.status_code == 200, response.text
    seen_by_sam = (await sam.get("/api/households/me")).json()
    assert seen_by_sam["tolerance_pct"] == 10
    assert {m["display_name"]: m["share_pct"] for m in seen_by_sam["members"]} == {"Alex": 60, "Sam": 40}


async def test_a_member_cannot_set_the_split():
    (alex, sam), ids = await household_with("Alex", "Sam")
    response = await sam.put("/api/households/me/split", json=split(ids, Alex=50, Sam=50))
    assert response.status_code == 403 and response.json() == {"detail": "ADMIN_ONLY"}


@pytest.mark.parametrize("shares", [{"Alex": 60, "Sam": 30}, {"Alex": 70, "Sam": 40}])
async def test_shares_must_add_up_to_100(shares):
    (alex, _sam), ids = await household_with("Alex", "Sam")
    response = await alex.put("/api/households/me/split", json=split(ids, **shares))
    assert response.status_code == 409 and response.json() == {"detail": "SHARES_MUST_ADD_UP_TO_100"}


async def test_every_member_must_be_listed_once():
    (alex, _sam, _kim), ids = await household_with("Alex", "Sam", "Kim")
    missing_kim = split(ids, Alex=60, Sam=40)
    sam_twice = {"tolerance_pct": 5, "shares": [{"user_id": ids["Alex"], "share_pct": 50},
                                                 {"user_id": ids["Sam"], "share_pct": 25},
                                                 {"user_id": ids["Sam"], "share_pct": 25}]}
    for body in (missing_kim, sam_twice):
        response = await alex.put("/api/households/me/split", json=body)
        assert response.status_code == 409 and response.json() == {"detail": "SHARES_MUST_LIST_EVERY_MEMBER"}


async def test_a_member_of_another_household_cannot_be_in_the_split():
    (alex, _sam), ids = await household_with("Alex", "Sam")
    (_bea,), other_ids = await household_with("Bea")
    body = {"tolerance_pct": 5, "shares": [{"user_id": ids["Alex"], "share_pct": 50},
                                           {"user_id": other_ids["Bea"], "share_pct": 50}]}
    response = await alex.put("/api/households/me/split", json=body)
    assert response.status_code == 409 and response.json() == {"detail": "SHARES_MUST_LIST_EVERY_MEMBER"}


@pytest.mark.parametrize("tolerance, share", [(-1, 50), (51, 50), (5, -10), (5, 101)])
async def test_out_of_range_values_are_rejected(tolerance, share):
    (alex, _sam), ids = await household_with("Alex", "Sam")
    response = await alex.put("/api/households/me/split", json=split(ids, tolerance=tolerance, Alex=share, Sam=100 - share))
    assert response.status_code == 422


async def test_a_refused_split_changes_nothing():
    (alex, _sam), ids = await household_with("Alex", "Sam")
    await alex.put("/api/households/me/split", json=split(ids, tolerance=10, Alex=60, Sam=40))
    await alex.put("/api/households/me/split", json=split(ids, tolerance=20, Alex=90, Sam=40))  # 130: refused
    household = (await alex.get("/api/households/me")).json()
    assert household["tolerance_pct"] == 10
    assert {m["display_name"]: m["share_pct"] for m in household["members"]} == {"Alex": 60, "Sam": 40}
