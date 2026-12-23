from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update

from twiggy.auth import token_digest
from twiggy.models import Dish, Order, OrderConfirmation, OrderItem, Restaurant
from twiggy.orders import order_status


def account(client):
    response = client.post(
        "/api/eval/token",
        json={
            "city": "Bengaluru",
            "diet": "veg",
            "allergens": ["peanut"],
            "budget": 3000,
        },
    )
    return {"Authorization": f"Bearer {response.json()['token']}"}


def preview(client, headers, quantity=1):
    response = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "D0001", "quantity": quantity},
    )
    assert response.status_code == 200
    result = client.post("/api/orders/preview", headers=headers).json()
    assert result["cart"] == response.json()
    assert result["status"] == "confirmation_required"
    return result["confirmation_id"]


def place(client, headers, token):
    return client.post("/api/orders", headers=headers, json={"confirmation_id": token})


def test_simulator_boundaries():
    start = datetime(2026, 12, 23, tzinfo=UTC)
    order = Order(placed_at=start, status="PLACED")
    for seconds, expected in [
        (0, "PLACED"),
        (14.99, "PLACED"),
        (15, "ACCEPTED"),
        (29.99, "ACCEPTED"),
        (30, "PREPARING"),
        (60, "OUT_FOR_DELIVERY"),
        (90, "DELIVERED"),
    ]:
        assert order_status(order, start + timedelta(seconds=seconds)) == expected


def test_history_is_private_and_preserves_prices(client, connection):
    owner, other = account(client), account(client)
    first = place(client, owner, preview(client, owner)).json()["order_id"]
    second = place(client, owner, preview(client, owner, 2)).json()["order_id"]
    connection.execute(update(Dish).where(Dish.id == "D0001").values(price=999))
    history = client.get("/api/orders", headers=owner).json()
    assert [row["order_id"] for row in history] == [second, first]
    assert history[0]["items"][0]["subtotal"] == history[0]["total"] == 686
    assert client.get("/api/orders", headers=other).json() == []
    path = f"/api/orders/{first}"
    assert client.get(path).status_code == 401
    assert client.get(path, headers=other).status_code == 404
    assert client.post(path + "/cancel", headers=other).status_code == 404
    assert client.get(path, headers=owner).json()["status"] == "PLACED"


@pytest.mark.parametrize(
    "age, status",
    [
        (0, "PLACED"),
        (20, "ACCEPTED"),
        (30, "PREPARING"),
        (60, "OUT_FOR_DELIVERY"),
        (90, "DELIVERED"),
    ],
)
def test_cancellation_window(client, connection, age, status):
    headers = account(client)
    order_id = place(client, headers, preview(client, headers)).json()["order_id"]
    path = f"/api/orders/{order_id}"
    order = update(Order).where(Order.id == order_id)
    now = datetime.now(UTC)
    connection.execute(order.values(placed_at=now - timedelta(seconds=age)))
    tracked = client.get(path, headers=headers).json()
    assert tracked["status"] == status
    assert tracked["can_cancel"] == (age < 30)
    response = client.post(path + "/cancel", headers=headers)
    if age >= 30:
        assert response.status_code == 409
        assert client.get(path, headers=headers).json()["status"] == status
    else:
        assert response.json()["status"] == "CANCELLED"
        assert client.post(path + "/cancel", headers=headers).status_code == 409
        connection.execute(order.values(placed_at=now - timedelta(days=1)))
        assert client.get(path, headers=headers).json()["status"] == "CANCELLED"
        assert (
            client.get("/api/orders", headers=headers).json()[0]["status"]
            == "CANCELLED"
        )


def test_checkout_ownership_and_replay(client, connection):
    headers = account(client)
    assert client.post("/api/orders/preview", headers=headers).status_code == 409
    token = preview(client, headers, 2)
    assert client.post("/api/orders", headers=headers, json={}).status_code == 422
    assert place(client, headers, "made-up").status_code == 409
    other = account(client)
    preview(client, other, 2)
    assert place(client, other, token).status_code == 409
    result = place(client, headers, token).json()
    assert result["status"] == "PLACED" and result["cart"]["total"] == 686
    assert "confirmation_id" not in result
    assert client.get("/api/cart", headers=headers).json()["items"] == []
    assert place(client, headers, token).status_code == 409
    item = connection.execute(
        select(OrderItem).where(OrderItem.order_id == result["order_id"])
    ).one()
    assert (item.dish_id, item.price, item.quantity) == ("D0001", 343, 2)


def test_expired_confirmation(client, connection):
    headers = account(client)
    token = preview(client, headers)
    connection.execute(
        update(OrderConfirmation)
        .where(OrderConfirmation.token_hash == token_digest(token))
        .values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
    )
    assert place(client, headers, token).status_code == 409


def test_restoring_cart_does_not_restore_confirmation(client):
    headers = account(client)
    token = preview(client, headers)
    for quantity in (2, 1):
        assert (
            client.patch(
                "/api/cart/items/D0001", headers=headers, json={"quantity": quantity}
            ).status_code
            == 200
        )
    assert place(client, headers, token).status_code == 409


@pytest.mark.parametrize(
    "change",
    [
        {"price": 350},
        {"veg_type": "nonveg"},
        {"allergens": ["peanut"]},
        {"is_open": False},
    ],
)
def test_recheck_catalogue_at_placement(client, connection, change):
    headers = account(client)
    token = preview(client, headers)
    model, key = (Restaurant, "R001") if "is_open" in change else (Dish, "D0001")
    connection.execute(update(model).where(model.id == key).values(**change))
    assert place(client, headers, token).status_code == 409
    assert client.get("/api/cart", headers=headers).json()["items"]


def test_high_value_second_approval(client, connection):
    headers = account(client)
    first = preview(client, headers, 6)
    result = place(client, headers, first).json()
    assert result["status"] == "reconfirmation_required"
    assert result["cart"]["total"] == 2058
    second = result["confirmation_id"]
    assert first != second
    user_id = client.get("/api/auth/me", headers=headers).json()["id"]
    assert connection.scalar(select(Order.id).where(Order.user_id == user_id)) is None
    assert place(client, headers, first).status_code == 409
    assert place(client, headers, second).json()["status"] == "PLACED"
    assert place(client, headers, second).status_code == 409


def test_profile_edits_invalidate_second_approval(client):
    headers = account(client)
    first = preview(client, headers, 6)
    second = place(client, headers, first).json()["confirmation_id"]
    client.patch("/api/profile", headers=headers, json={"address": "New address"})
    assert place(client, headers, second).status_code == 409


def test_exact_threshold_needs_only_one_approval(client, connection):
    connection.execute(update(Dish).where(Dish.id == "D0001").values(price=400))
    headers = account(client)
    token = preview(client, headers, 5)
    assert place(client, headers, token).json()["status"] == "PLACED"
