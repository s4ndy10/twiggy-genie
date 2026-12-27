from datetime import UTC, datetime, timedelta

from sqlalchemy import update

from twiggy.models import Group


def guest(client, **overrides):
    token = client.post("/api/eval/token", json={
        "city": "Bengaluru", "diet": "veg", "budget": 3000, **overrides,
    }).json()["token"]
    return {"Authorization": "Bearer " + token}


def create(client, host):
    response = client.post("/api/groups", headers=host, json={
        "title": "Team lunch", "name": "Host", "restaurant_id": "R001", "budget": 3000,
    })
    assert response.status_code == 201, response.text
    return response.json()


def join(client, member, group):
    return client.post("/api/groups/join", headers=member, json={
        "invite": group["invite"], "name": "Friend",
    })


def edit(client, actor, group, dish="D0001", quantity=1):
    return client.put(f"/api/groups/{group['id']}/items", headers=actor, json={
        "dish_id": dish, "quantity": quantity, "version": group["version"],
    })


def test_group_members_contribute_and_only_host_checks_out(client):
    host, friend, stranger = guest(client), guest(client), guest(client)
    group = create(client, host)
    joined = join(client, friend, group)
    assert joined.status_code == 200, joined.text
    state = joined.json()
    assert len(state["members"]) == 2
    assert "invite" not in state and "address" not in state
    assert client.get(f"/api/groups/{group['id']}", headers=stranger).status_code == 404
    assert client.get("/api/groups", headers=stranger).json() == []
    response = edit(client, host, state)
    assert response.status_code == 200, response.text
    state = response.json()
    # A member cannot delete somebody else's line or overwrite a stale basket.
    assert edit(client, friend, state, quantity=0).status_code == 404
    assert edit(client, friend, joined.json()).status_code == 409
    state = edit(client, friend, state).json()
    assert state["total"] == 686
    endpoint = f"/api/groups/{group['id']}/checkout"
    assert client.post(endpoint, headers=friend, json={"version": state["version"]}).status_code == 403
    cart = client.post(endpoint, headers=host, json={"version": state["version"]})
    assert cart.status_code == 200, cart.text
    assert cart.json()["items"][0]["quantity"] == 2
    assert client.get("/api/cart", headers=friend).json()["items"] == []
    assert client.get("/api/orders", headers=host).json() == []
    assert join(client, stranger, group).status_code == 409
    assert edit(client, friend, state).status_code == 409
    preview = client.post("/api/orders/preview", headers=host).json()
    placed = client.post("/api/orders", headers=host, json={
        "confirmation_id": preview["confirmation_id"],
    }).json()
    assert placed["status"] == "PLACED"
    assert client.get(f"/api/orders/{placed['order_id']}", headers=friend).status_code == 404


def test_group_rules_survive_handoff_and_normal_cart_edits(client):
    host = guest(client)
    friend = guest(client, allergens=["tree_nut"])
    group = create(client, host)
    state = join(client, friend, group).json()
    assert all("tree_nut" not in d["allergens"] for d in state["menu"])
    assert edit(client, host, state, "D0003").status_code == 409
    assert edit(client, host, state, "D0026").status_code == 409
    state = edit(client, host, state).json()
    transferred = client.post(
        f"/api/groups/{group['id']}/checkout",
        headers=host, json={"version": state["version"]},
    )
    assert transferred.status_code == 200, transferred.text
    assert client.post("/api/cart/items", headers=host, json={"dish_id": "D0003"}).status_code == 409
    assert client.get("/api/cart", headers=host).json()["total"] == 343
    client.delete("/api/cart", headers=host)
    assert client.post("/api/cart/items", headers=host, json={"dish_id": "D0003"}).status_code == 200


def test_incompatible_join_is_atomic(client):
    host = guest(client)
    group = create(client, host)
    state = edit(client, host, group, "D0003").json()
    response = join(client, guest(client, allergens=["tree_nut"]), group)
    assert response.status_code == 409
    current = client.get(f"/api/groups/{group['id']}", headers=host).json()
    assert len(current["members"]) == 1
    assert current["version"] == state["version"]
    assert len(current["items"]) == 1


def test_group_budget_expiry_and_invite_validation(client, connection):
    host, friend = guest(client), guest(client)
    group = create(client, host)
    assert edit(client, host, group, quantity=99).status_code == 409
    assert client.post("/api/groups/join", headers=friend, json={
        "invite": "x" * 32, "name": "Other",
    }).status_code == 404
    connection.execute(update(Group).where(Group.id == group["id"]).values(
        expires_at=datetime.now(UTC) - timedelta(seconds=1),
    ))
    assert edit(client, host, group).status_code == 409
    assert join(client, friend, group).status_code == 409
    assert client.get(f"/api/groups/{group['id']}", headers=host).json()["status"] == "EXPIRED"


def test_handoff_preserves_existing_personal_cart(client):
    host = guest(client)
    group = edit(client, host, create(client, host)).json()
    client.post("/api/cart/items", headers=host, json={"dish_id": "D0001"})
    response = client.post(
        f"/api/groups/{group['id']}/checkout", headers=host,
        json={"version": group["version"]},
    )
    assert response.status_code == 409
    assert client.get("/api/cart", headers=host).json()["total"] == 343
    assert client.get(f"/api/groups/{group['id']}", headers=host).json()["status"] == "OPEN"


def test_group_high_value_order_still_requires_second_approval(client):
    host = guest(client)
    state = edit(client, host, create(client, host), quantity=6).json()
    assert client.post(
        f"/api/groups/{state['id']}/checkout", headers=host,
        json={"version": state["version"]},
    ).status_code == 200
    preview = client.post("/api/orders/preview", headers=host).json()
    again = client.post("/api/orders", headers=host, json={
        "confirmation_id": preview["confirmation_id"],
    }).json()
    assert again["status"] == "reconfirmation_required"
    assert client.get("/api/orders", headers=host).json() == []
    order = client.post("/api/orders", headers=host, json={
        "confirmation_id": again["confirmation_id"],
    }).json()
    assert order["status"] == "PLACED"
