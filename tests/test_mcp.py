import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


def eval_headers(client):
    response = client.post(
        "/api/eval/token",
        json={
            "diet": "veg",
            "city": "Bengaluru",
            "allergens": ["peanut"],
            "budget": 500,
        },
    )
    return {"Authorization": f"Bearer {response.json()['token']}"}


def test_mcp_requires_current_bearer(client):
    for headers in ({}, {"Authorization": "Bearer invalid"}):
        assert (
            client.post("/mcp", headers=headers, follow_redirects=False).status_code
            == 401
        )
    headers = eval_headers(client)
    assert client.post("/api/auth/logout", headers=headers).status_code == 204
    assert client.post("/mcp", headers=headers).status_code == 401


def test_official_mcp_client(client):
    headers = eval_headers(client)

    async def connect():
        async with (
            httpx2.AsyncClient(
                transport=httpx2.ASGITransport(app=client.app), headers=headers
            ) as http,
            streamable_http_client(
                "http://127.0.0.1:8000/mcp", http_client=http
            ) as streams,
            ClientSession(*streams, read_timeout_seconds=5) as session,
        ):
            info = await session.initialize()
            assert info.server_info.name == "Twiggy"
            await session.list_tools()

    client.portal.call(connect)
