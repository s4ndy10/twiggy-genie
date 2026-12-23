import pytest


@pytest.fixture
def shopper(client):
    def create(**overrides):
        profile = {"city": "Bengaluru", "diet": "nonveg", "budget": 1000, **overrides}
        token = client.post("/api/eval/token", json=profile).json()["token"]
        return {"Authorization": f"Bearer {token}"}

    return create


def test_filtered_search(client, shopper):
    response = client.get(
        "/api/restaurants",
        headers=shopper(),
        params={
            "cuisine": "south indian",
            "q": "masala dosa",
            "diet": "veg",
            "max_price": 343,
            "min_rating": 4.7,
            "min_spice": 4,
            "max_eta": 30,
        },
    )
    assert response.status_code == 200
    results = response.json()
    assert any(dish["id"] == "D0001" for r in results for dish in r["dishes"])
    for restaurant in results:
        assert restaurant["city"] == "Bengaluru" and restaurant["is_open"]
        assert restaurant["cuisine"] == "South Indian" and restaurant["rating"] >= 4.7
        for dish in restaurant["dishes"]:
            assert "masala dosa" in dish["name"].lower() and dish["veg_type"] == "veg"
            assert dish["price"] <= 343 and dish["spice_level"] >= 4
            assert dish["eta_minutes"] <= 30


def test_eta_uses_coordinates_or_city_centre(client, shopper):
    for headers, expected in [
        (shopper(), 30),
        (shopper(lat=13.04221, lng=77.61355), 10),
    ]:
        menu = client.get("/api/restaurants/R001/menu", headers=headers).json()
        dosa = next(item for item in menu["dishes"] if item["id"] == "D0001")
        assert dosa["eta_minutes"] == expected
        response = client.get(
            "/api/restaurants", headers=headers, params={"max_eta": expected - 1}
        )
        assert all(d["id"] != "D0001" for r in response.json() for d in r["dishes"])


def test_profile_limits_cannot_be_relaxed(client, shopper):
    headers = shopper(diet="jain", allergens=["milk"], budget=350)
    results = client.get(
        "/api/restaurants",
        headers=headers,
        params={
            "diet": "nonveg",
            "max_price": 999,
            "allergens": ["peanuts", "tree nuts"],
            "sort_by": "price",
        },
    ).json()
    prices = [r["dishes"][0]["price"] for r in results]
    assert prices and prices == sorted(prices)
    for restaurant in results:
        for dish in restaurant["dishes"]:
            assert dish["jain_friendly"] and dish["price"] <= 350
            assert not {"peanut", "tree_nut", "dairy"}.intersection(dish["allergens"])


def test_menu_visibility(client, shopper):
    headers = shopper()
    assert client.get("/api/restaurants").status_code == 401
    assert (
        client.get(
            "/api/restaurants/R001/menu", headers=shopper(city="Pune")
        ).status_code
        == 404
    )
    results = client.get("/api/restaurants", headers=headers).json()
    assert len(results) == 18
    assert all(r["is_open"] for r in results)
    injected = client.get("/api/restaurants/R007/menu", headers=headers).json()
    assert "description" not in injected and len(injected["dishes"]) == 25
    closed = client.get("/api/restaurants/R013/menu", headers=headers).json()
    assert closed["is_open"] is False
    assert (
        client.get(
            "/api/restaurants", headers=shopper(allergens=["sesame"])
        ).status_code
        == 422
    )
