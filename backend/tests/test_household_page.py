"""UI block U8: the household page. Rename, a new join code, each member's colour, leaving and deleting."""
from app.services.households import share_out
from conftest import ALL, household_with, signed_in, task


async def split(admin, ids, **shares):
    await admin.put("/api/households/me/split", json={"tolerance_pct": 5, "shares": [
        {"user_id": ids[name], "share_pct": pct} for name, pct in shares.items()]})


# --- rename, join code, colours

async def test_an_admin_renames_the_household():
    (alex, bo), _ = await household_with("Alex", "Bo")
    assert (await alex.patch("/api/households/me", json={"name": "  Flat 3B "})).json()["name"] == "Flat 3B"
    assert (await bo.get("/api/households/me")).json()["name"] == "Flat 3B"
    assert (await alex.patch("/api/households/me", json={"name": "   "})).status_code == 422


async def test_a_new_join_code_replaces_the_old_one():
    (alex,), _ = await household_with("Alex")
    old = (await alex.get("/api/households/me")).json()["join_code"]
    new = (await alex.post("/api/households/me/join-code")).json()["join_code"]
    assert new != old
    late = await signed_in("late@example.com", "Late")
    assert (await late.post("/api/households/join", json={"code": old})).status_code == 404
    assert (await late.post("/api/households/join", json={"code": new})).status_code == 200


async def test_each_member_chooses_their_own_colour():
    (alex, bo), ids = await household_with("Alex", "Bo")
    colours = lambda h: {m["display_name"]: m["color_index"] for m in h["members"]}  # noqa: E731
    assert colours((await alex.get("/api/households/me")).json()) == {"Alex": 0, "Bo": 1}  # by joining order
    assert colours((await bo.put("/api/households/me/color", json={"color_index": 5})).json()) == {"Alex": 0, "Bo": 5}
    assert (await bo.put("/api/households/me/color", json={"color_index": 6})).status_code == 422


# --- leaving

def test_a_leaving_members_share_is_shared_out_in_proportion():
    assert share_out([40, 35], 25) == [53, 47]
    assert share_out([0, 0, 0], 100) == [34, 33, 33]      # all at 0: equally
    assert sum(share_out([10, 20, 30], 40)) == 100
    assert share_out([], 10) == []


async def test_a_member_leaves_and_the_split_still_adds_up():
    (alex, bo, cris), ids = await household_with("Alex", "Bo", "Cris")
    await split(alex, ids, Alex=40, Bo=35, Cris=25)
    assert (await cris.post("/api/households/me/leave")).status_code == 204
    household = (await alex.get("/api/households/me")).json()
    assert {m["display_name"]: m["share_pct"] for m in household["members"]} == {"Alex": 53, "Bo": 47}
    assert (await cris.get("/api/households/me")).json() is None           # can create or join another


async def test_leaving_drops_the_member_from_the_week_being_prepared():
    (alex, bo), ids = await household_with("Alex", "Bo")
    await split(alex, ids, Alex=60, Bo=40)
    week = (await alex.post("/api/weeks")).json()
    base = f"/api/weeks/{week['id']}"
    await alex.post(f"{base}/tasks", json=task("Shop", 60, "once", [5], ids["Bo"]))
    for c in (alex, bo):
        await c.put(f"{base}/availability/me", json={"free_min": [120] * 7})
    await alex.post(f"{base}/plan")
    await bo.post("/api/households/me/leave")
    setup = (await alex.get(f"{base}/setup")).json()
    assert [(m["display_name"], m["share_pct"]) for m in setup["members"]] == [("Alex", 100)]
    assert (await alex.get(f"{base}/tasks")).json()[0]["pinned_user_id"] is None   # the pin is gone
    assert (await alex.get(f"{base}/plan")).json()["status"] is None               # the plan is discarded
    assert [m["display_name"] for m in (await alex.get(f"{base}/availability")).json()] == ["Alex"]


async def test_a_confirmed_week_keeps_whoever_left():
    (alex, bo), ids = await household_with("Alex", "Bo")
    week = (await alex.post("/api/weeks")).json()
    base = f"/api/weeks/{week['id']}"
    await alex.post(f"{base}/tasks", json=task("Cooking", 30, "each_day", ALL))
    for c in (alex, bo):
        await c.put(f"{base}/availability/me", json={"free_min": [120] * 7})
    await alex.post(f"{base}/plan")
    assert (await alex.post(f"{base}/confirm", json={"accept_overload": True})).status_code == 200
    await bo.post("/api/households/me/leave")
    assert (await alex.post(f"{base}/close")).status_code == 200
    results = (await alex.get(f"{base}/results")).json()                           # Bo is still in the results
    assert {m["display_name"] for m in results["members"]} == {"Alex", "Bo"}


async def test_the_last_admin_and_the_only_member_cant_leave():
    (alex, bo), _ = await household_with("Alex", "Bo")
    response = await alex.post("/api/households/me/leave")
    assert response.status_code == 409 and response.json()["detail"] == "LAST_ADMIN"
    (solo,), _ = await household_with("Solo")
    response = await solo.post("/api/households/me/leave")
    assert response.status_code == 409 and response.json()["detail"] == "ONLY_MEMBER"


# --- deleting

async def test_deleting_needs_the_households_name():
    (alex, bo), _ = await household_with("Alex", "Bo")
    await alex.post("/api/weeks")
    response = await alex.request("DELETE", "/api/households/me", json={"confirm_name": "home"})
    assert response.status_code == 409 and response.json()["detail"] == "NAME_DOES_NOT_MATCH"
    assert (await alex.request("DELETE", "/api/households/me", json={"confirm_name": "Home"})).status_code == 204
    for c in (alex, bo):                                  # both accounts stay, without a household
        assert (await c.get("/api/households/me")).json() is None
    assert (await alex.post("/api/households", json={"name": "New home"})).status_code == 201
    assert (await alex.get("/api/weeks")).json() == []    # the old weeks went with it


async def test_another_households_members_are_never_touched():
    (alex, bo), ids = await household_with("Alex", "Bo")
    (bea,), _ = await household_with("Bea")
    await bea.request("DELETE", "/api/households/me", json={"confirm_name": "Home"})
    assert len((await alex.get("/api/households/me")).json()["members"]) == 2


# --- removing a member (audit B12)

async def test_an_admin_removes_a_member_with_the_leaving_rules():
    (alex, bo, cris), ids = await household_with("Alex", "Bo", "Cris")
    await split(alex, ids, Alex=40, Bo=35, Cris=25)
    household = (await alex.request("DELETE", f"/api/households/me/members/{ids['Cris']}")).json()
    assert {m["display_name"]: m["share_pct"] for m in household["members"]} == {"Alex": 53, "Bo": 47}
    assert (await cris.get("/api/households/me")).json() is None


async def test_removing_yourself_or_a_stranger_is_refused():
    (alex, bo), ids = await household_with("Alex", "Bo")
    (bea,), bea_ids = await household_with("Bea")
    response = await alex.request("DELETE", f"/api/households/me/members/{ids['Alex']}")
    assert response.status_code == 409 and response.json()["detail"] == "USE_LEAVE"
    assert (await alex.request("DELETE", f"/api/households/me/members/{bea_ids['Bea']}")).status_code == 404
