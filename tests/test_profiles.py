import pytest

from scripts.seed_data import load_intents

PROFILE = {
    "diet": "eggetarian",
    "allergens": ["peanuts"],
    "city": "Delhi",
    "budget": 650,
}


def create_user(client, profile):
    response = client.post("/api/eval/token", json=profile)
    assert response.status_code == 200
    assert set(response.json()) == {"token"}
    return {"Authorization": f"Bearer {response.json()['token']}"}


def test_eval_tokens_isolate_identical_profiles(client):
    first = create_user(client, PROFILE)
    second = create_user(client, PROFILE)
    assert first != second
    assert (
        client.get("/api/auth/me", headers=first).json()["id"]
        != client.get("/api/auth/me", headers=second).json()["id"]
    )
    edited = client.patch("/api/profile", headers=first, json={"budget": 250}).json()
    assert edited["budget"] == 250 and edited["allergens"] == ["peanut"]
    original = client.get("/api/profile", headers=second).json()
    assert original == {
        **PROFILE,
        "allergens": ["peanut"],
        "address": None,
        "lat": None,
        "lng": None,
    }


def test_competition_profiles(client):
    for intent in load_intents():
        profile = intent["profile"]
        headers = create_user(client, profile)
        stored = client.get("/api/profile", headers=headers).json()
        assert profile.items() <= stored.items()
        assert stored["budget"] == profile.get("budget", 500)


def test_dairy_ingredient_names_share_the_catalogue_exclusion(client):
    headers = create_user(client, {**PROFILE, "city": "Bengaluru"})
    response = client.get(
        "/api/restaurants",
        headers=headers,
        params={"allergens": ["milk", "butter", "paneer", "ghee", "cream", "whey"]},
    )
    assert response.status_code == 200
    dishes = [d for menu in response.json() for d in menu["dishes"]]
    assert dishes and all("dairy" not in d["allergens"] for d in dishes)
    assert (
        client.get(
            "/api/restaurants",
            headers=headers,
            params={"allergens": ["ghee", "sesame"]},
        ).status_code
        == 422
    )


def test_signup_profile_and_location_changes(client):
    signup = client.post(
        "/api/auth/signup",
        json={"email": "profile@example.com", "password": "test-only-pass"},
    )
    headers = {"Authorization": f"Bearer {signup.json()['token']}"}
    location = {"address": "Example Road", "lat": 28.6, "lng": 77.2}
    profile = {
        **PROFILE,
        **location,
        "allergens": [" Tree Nuts ", "tree_nut", "Milk", "sesame"],
    }
    saved = client.patch("/api/profile", headers=headers, json=profile).json()
    assert saved["allergens"] == ["dairy", "sesame", "tree_nut"]
    assert location.items() <= saved.items()
    updated = client.patch(
        "/api/profile", headers=headers, json={"city": "Mumbai"}
    ).json()
    assert all(updated[key] is None for key in location)
    assert updated["diet"] == PROFILE["diet"]


@pytest.mark.parametrize(
    "invalid",
    [
        {"diet": "vegan"},
        {"allergens": [" "]},
        {"budget": -1},
        {"city": " "},
        {"lat": 12},
        {"user_id": 1},
    ],
)
def test_invalid_input(client, invalid):
    assert (
        client.post("/api/eval/token", json={**PROFILE, **invalid}).status_code == 422
    )
    headers = create_user(client, PROFILE)
    assert (
        client.patch("/api/profile", headers=headers, json=invalid).status_code == 422
    )


def test_profile_requires_authentication(client):
    assert client.get("/api/profile").status_code == 401
    assert client.patch("/api/profile", json=PROFILE).status_code == 401
