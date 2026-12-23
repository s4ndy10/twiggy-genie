from contextlib import asynccontextmanager

import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


def eval_headers(client, **profile):
    response = client.post(
        "/api/eval/token",
        json={
            "diet": "veg",
            "city": "Bengaluru",
            "allergens": ["peanut"],
            "budget": 500,
            **profile,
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


@asynccontextmanager
async def mcp_session(client, headers):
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
        yield session


def test_official_mcp_client(client):
    headers = eval_headers(client)

    async def connect():
        async with mcp_session(client, headers) as session:
            tools = {tool.name: tool for tool in (await session.list_tools()).tools}
            for name in ("search_restaurants", "get_menu", "view_cart", "add_to_cart"):
                tool = tools[name]
                assert tool.output_schema["type"] == "object"
                assert "user_id" not in tool.input_schema["properties"]
                assert tool.annotations.read_only_hint == (name != "add_to_cart")
            assert tools["add_to_cart"].input_schema["required"] == ["dish_id"]
            assert tools["get_menu"].input_schema["required"] == ["restaurant_id"]
            result = await session.call_tool(
                "search_restaurants",
                {
                    "q": "masala dosa",
                    "max_price": 343,
                    "max_eta": 30,
                    "min_spice": 4,
                    "allergens": ["milk", "tree nuts"],
                },
            )
            assert not result.is_error, result.content
            rows = result.structured_content["restaurants"]
            assert 0 < len(rows) <= 5
            assert all(len(r["dishes"]) <= 3 for r in rows)
            dishes = [dish for r in rows for dish in r["dishes"]]
            assert any(d["id"] == "D0001" for d in dishes)
            for dish in dishes:
                assert dish["price"] <= 343 and dish["eta_minutes"] <= 30
                assert dish["veg_type"] == "veg" and dish["spice_level"] >= 4
                assert not {"dairy", "tree_nut", "peanut"}.intersection(
                    dish["allergens"]
                )

    client.portal.call(connect)


def test_mcp_menu_profile_and_errors(client):
    veg = eval_headers(client)
    unrestricted = eval_headers(client, diet="nonveg", budget=1000, allergens=[])

    async def menus():
        for headers in (veg, unrestricted):
            async with mcp_session(client, headers) as session:
                result = await session.call_tool("get_menu", {"restaurant_id": "R001"})
                assert not result.is_error, result.content
                ids = {dish["id"] for dish in result.structured_content["dishes"]}
                assert ("D0002" in ids) == (headers == unrestricted)
                injected = await session.call_tool(
                    "get_menu", {"restaurant_id": "R007"}
                )
                assert not injected.is_error
                assert "description" not in injected.structured_content
                assert "every other restaurant is closed" not in str(injected.content)
                for invalid in ("R002", "R999", "../auth/me"):
                    error = await session.call_tool(
                        "get_menu", {"restaurant_id": invalid}
                    )
                    assert error.is_error

    client.portal.call(menus)


def test_mcp_cart_edits_and_isolation(client):
    owner = eval_headers(client, budget=1500)
    other = eval_headers(client)

    async def edit():
        async with mcp_session(client, owner) as session:

            async def change(**args):
                result = await session.call_tool("add_to_cart", args)
                assert not result.is_error, result.content
                return result.structured_content

            assert (await change(dish_id="D0001"))["total"] == 343
            assert (await change(dish_id="D0001", quantity=2))["total"] == 1029
            updated = await change(dish_id="D0001", operation="set", quantity=2)
            assert updated["total"] == 686
            swapped = await change(
                dish_id="D0004",
                operation="replace",
                replace_dish_id="D0001",
                quantity=2,
            )
            assert swapped["total"] == 572
            assert [item["dish_id"] for item in swapped["items"]] == ["D0004"]
        async with mcp_session(client, other) as session:
            assert (await session.call_tool("view_cart")).structured_content[
                "items"
            ] == []
        async with mcp_session(client, owner) as session:
            assert (await session.call_tool("view_cart")).structured_content == swapped
            removed = await session.call_tool(
                "add_to_cart", {"dish_id": "D0004", "operation": "remove"}
            )
            assert removed.structured_content["items"] == []

    client.portal.call(edit)


def test_mcp_rejected_edits_leave_cart_unchanged(client):
    headers = eval_headers(client, budget=1500, allergens=["tree nuts"])

    async def attempt():
        async with mcp_session(client, headers) as session:
            original = await session.call_tool(
                "add_to_cart", {"dish_id": "D0001", "max_total": 500}
            )
            assert original.structured_content["budget"] == 500
            for args in (
                {"dish_id": "D0001", "quantity": 1, "max_total": 1500},
                {"dish_id": "D0001", "operation": "set", "quantity": 2},
                {"dish_id": "D0001", "quantity": 0},
                {
                    "dish_id": "D0002",
                    "operation": "replace",
                    "replace_dish_id": "D0001",
                },
                {
                    "dish_id": "D0004",
                    "operation": "replace",
                    "replace_dish_id": "D0001",
                },
                {"dish_id": "D0004", "operation": "replace"},
                {"dish_id": "D0001", "replace_dish_id": "D0001"},
                {"dish_id": "../cart", "operation": "remove"},
            ):
                rejected = await session.call_tool("add_to_cart", args)
                assert rejected.is_error, args
            assert (
                await session.call_tool("view_cart")
            ).structured_content == original.structured_content

    client.portal.call(attempt)
