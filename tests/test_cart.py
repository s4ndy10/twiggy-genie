import pytest


def shopper(client, **changes):
    profile = {"diet": "veg", "city": "Bengaluru", "budget": 1500, **changes}
    token = client.post("/api/eval/token", json=profile).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def add(client, headers, dish_id, **options):
    return client.post(
        "/api/cart/items", headers=headers, json={"dish_id": dish_id, **options}
    )


def view(client, headers):
    return client.get("/api/cart", headers=headers).json()


def test_cart_lifecycle(client):
    headers = shopper(client)
    assert view(client, headers)["items"] == []
    assert add(client, headers, "D0001").json()["total"] == 343
    assert add(client, headers, "D0001").json()["total"] == 686
    result = client.patch(
        "/api/cart/items/D0001", headers=headers, json={"quantity": 1}
    )
    assert result.json()["total"] == 343
    cart = add(client, headers, "D0004").json()
    assert cart["total"] == 629 and cart["eta_minutes"] == 38
    assert view(client, headers) == cart
    removed = client.delete("/api/cart/items/D0001", headers=headers).json()
    assert removed["total"] == 286 and removed["version"] > cart["version"]
    assert client.delete("/api/cart", headers=headers).json()["items"] == []
    assert view(client, headers)["total"] == 0


def test_swap_is_atomic_and_private(client):
    first, second = shopper(client), shopper(client)
    original = add(client, first, "D0001").json()
    assert add(client, first, "D0002", replace_dish_id="D0001").status_code == 409
    assert add(client, first, "D0151").status_code == 409
    assert view(client, first) == original
    assert client.delete("/api/cart/items/D0001", headers=second).status_code == 404
    assert view(client, second)["items"] == []
    swapped = add(client, first, "D0004", replace_dish_id="D0001", quantity=2).json()
    assert swapped["total"] == 572 and len(swapped["items"]) == 1
    assert view(client, first) == swapped


@pytest.mark.parametrize(
    "dish,profile,reason",
    [
        ("D0002", {}, "diet"),
        ("D0001", {"diet": "jain"}, "diet"),
        ("D0159", {}, "diet"),
        ("D0002", {"diet": "eggetarian"}, "diet"),
        ("D0003", {"allergens": ["tree nuts"]}, "allergen"),
        ("D0001", {"allergens": ["sesame"]}, "verify"),
        ("D0301", {}, "closed"),
        ("D0026", {}, "city"),
        ("D0001", {"budget": 342}, "budget"),
    ],
)
def test_guardrails(client, dish, profile, reason):
    headers = shopper(client, **profile)
    result = add(client, headers, dish)
    assert result.status_code == 409 and reason in result.json()["detail"]
    assert view(client, headers)["items"] == []


def test_request_budget_and_profile_change(client):
    headers = shopper(client, diet="eggetarian")
    original = add(client, headers, "D0159", max_total=400).json()
    assert original["total"] == 223
    assert add(client, headers, "D0159").status_code == 409
    assert (
        client.patch(
            "/api/cart/items/D0159",
            headers=headers,
            json={"quantity": 2, "max_total": 600},
        ).status_code
        == 409
    )
    assert view(client, headers) == original
    client.patch("/api/profile", headers=headers, json={"allergens": ["eggs"]})
    updated = view(client, headers)
    assert updated["version"] > original["version"] and "allergen" in updated["issue"]
    cleared = client.delete("/api/cart/items/D0159", headers=headers).json()
    assert cleared["budget"] == 1500 and cleared["issue"] is None


def test_untrusted_inputs(client):
    headers = shopper(client)
    assert client.get("/api/cart").status_code == 401
    assert add(client, headers, "bad").status_code == 404
    for options in ({"price": 1}, {"user_id": 1}, {"quantity": 0}, {"quantity": True}):
        assert add(client, headers, "D0001", **options).status_code == 422
