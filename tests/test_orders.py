from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update

from twiggy.auth import token_digest
from twiggy.models import Dish, Order, OrderConfirmation, OrderItem, Restaurant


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
