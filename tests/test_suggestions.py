from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from twiggy.suggestions import time_context


@pytest.mark.parametrize("hour,label", [
    (5, "Breakfast"), (11, "Lunch"), (16, "Evening snacks"),
    (19, "Dinner"), (23, "Late-night bites"),
])
def test_india_local_time_boundaries(hour, label):
    local = datetime(2026, 12, 27, hour, tzinfo=ZoneInfo("Asia/Kolkata"))
    assert time_context(local.astimezone(ZoneInfo("UTC")))[0] == label


def test_suggestions_respect_profile_and_dont_mutate_cart(client):
    assert client.get("/api/suggestions").status_code == 401
    token = client.post("/api/eval/token", json={
        "city": "Mumbai", "diet": "veg", "budget": 300, "allergens": ["dairy"],
    }).json()["token"]
    headers = {"Authorization": "Bearer " + token}
    response = client.get("/api/suggestions", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["city"] == "Mumbai" and data["timezone"] == "Asia/Kolkata"
    assert data["picks"]
    for option in data["picks"]:
        dish = option["dish"]
        assert dish["veg_type"] == "veg" and dish["price"] <= 300
        assert "dairy" not in dish["allergens"]
    assert client.get("/api/cart", headers=headers).json()["items"] == []
