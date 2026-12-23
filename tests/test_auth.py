from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update

from twiggy.auth import token_digest
from twiggy.models import AuthSession, User

CREDENTIALS = {"email": "Alice@example.com", "password": "test-password-123"}


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def signup(client, email):
    response = client.post("/api/auth/signup", json={**CREDENTIALS, "email": email})
    assert response.status_code == 201
    assert set(response.json()) == {"token"}
    return response.json()["token"]


def test_signup_login_and_logout(client, connection):
    token = signup(client, CREDENTIALS["email"])
    account = client.get("/api/auth/me", headers=bearer(token)).json()
    assert account == {"id": account["id"], "email": "alice@example.com"}
    stored = connection.scalar(
        select(User.password_hash).where(User.id == account["id"])
    )
    assert stored.startswith("$argon2id$")
    assert connection.scalar(
        select(AuthSession.token_hash).where(AuthSession.user_id == account["id"])
    ) == token_digest(token)

    credentials = {**CREDENTIALS, "email": account["email"]}
    assert client.post("/api/auth/signup", json=credentials).status_code == 409
    login = client.post("/api/auth/login", json=credentials)
    assert login.status_code == 200
    second = login.json()["token"]
    assert second != token
    assert client.post("/api/auth/logout", headers=bearer(token)).status_code == 204
    assert client.get("/api/auth/me", headers=bearer(token)).status_code == 401
    assert client.get("/api/auth/me", headers=bearer(second)).json() == account


def test_identity_and_expiry(client, connection):
    first = signup(client, CREDENTIALS["email"])
    second = signup(client, "bob@example.com")
    alice = client.get("/api/auth/me", headers=bearer(first)).json()
    bob = client.get(
        f"/api/auth/me?user_id={alice['id']}", headers=bearer(second)
    ).json()
    assert bob["id"] != alice["id"]
    assert bob["email"] == "bob@example.com"
    connection.execute(
        update(AuthSession)
        .where(AuthSession.token_hash == token_digest(first))
        .values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
    )
    for headers in ({}, bearer("invalid"), bearer(first)):
        assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_rejected_credentials(client):
    signup(client, CREDENTIALS["email"])
    for change in ({"password": "wrong-password"}, {"email": "unknown@example.com"}):
        response = client.post("/api/auth/login", json={**CREDENTIALS, **change})
        assert response.status_code == 401
        assert response.json() == {"detail": "Invalid email or password"}
    response = client.post("/api/auth/signup", json={**CREDENTIALS, "password": "tiny"})
    assert response.status_code == 422
    assert "tiny" not in response.text
