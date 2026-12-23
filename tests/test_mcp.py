from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta

import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from sqlalchemy import update

from twiggy.auth import token_digest
from twiggy.models import OrderConfirmation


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
            read_only = {"search_restaurants", "get_menu", "view_cart", "track_order"}
            assert set(tools) == read_only | {
                "add_to_cart",
                "preview_order",
                "place_order",
                "cancel_order",
            }
            for name, tool in tools.items():
                assert tool.output_schema["type"] == "object"
                assert "user_id" not in tool.input_schema["properties"]
                assert tool.annotations.read_only_hint == (name in read_only)
            assert tools["place_order"].input_schema["required"] == ["confirmation_id"]
            assert tools["place_order"].annotations.destructive_hint
            assert tools["cancel_order"].annotations.destructive_hint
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


async def call(session, name, **args):
    result = await session.call_tool(name, args)
    assert not result.is_error, result.content
    return result.structured_content


def test_mcp_expired_confirmation(client, connection):
    headers = eval_headers(client)

    async def checkout():
        async with mcp_session(client, headers) as session:
            await call(session, "add_to_cart", dish_id="D0001")
            preview = await call(session, "preview_order")
            token = preview["confirmation_id"]
            connection.execute(
                update(OrderConfirmation)
                .where(OrderConfirmation.token_hash == token_digest(token))
                .values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
            )
            result = await session.call_tool("place_order", {"confirmation_id": token})
            assert result.is_error and "expired" in result.content[0].text
            assert (await call(session, "view_cart"))["total"] == 343

    client.portal.call(checkout)


def test_mcp_checkout_and_order_isolation(client):
    owner, other = eval_headers(client), eval_headers(client)

    async def checkout():
        async with mcp_session(client, owner) as session:
            assert (await session.call_tool("preview_order")).is_error
            assert (await session.call_tool("place_order", {})).is_error
            await call(session, "add_to_cart", dish_id="D0001")
            preview = await call(session, "preview_order")
            assert preview["status"] == "confirmation_required"
            approval = {"confirmation_id": preview["confirmation_id"]}
        async with mcp_session(client, other) as session:
            await call(session, "add_to_cart", dish_id="D0001")
            assert (await session.call_tool("place_order", approval)).is_error
        async with mcp_session(client, owner) as session:
            order = await call(session, "place_order", **approval)
            assert order["status"] == "PLACED"
            assert (await session.call_tool("place_order", approval)).is_error
            assert (await call(session, "view_cart"))["items"] == []
            ref = {"order_id": order["order_id"]}
            assert (await call(session, "track_order", **ref))["total"] == 343
        async with mcp_session(client, other) as session:
            for name in ("track_order", "cancel_order"):
                assert (await session.call_tool(name, ref)).is_error
        async with mcp_session(client, owner) as session:
            assert (await call(session, "cancel_order", **ref))["status"] == "CANCELLED"
            assert not (await call(session, "track_order", **ref))["can_cancel"]
            assert (await session.call_tool("cancel_order", ref)).is_error

    client.portal.call(checkout)


def test_mcp_reconfirmation_and_stale_preview(client):
    headers = eval_headers(client, budget=3000)

    async def checkout():
        async with mcp_session(client, headers) as session:
            await call(session, "add_to_cart", dish_id="D0001", quantity=5)
            stale = await call(session, "preview_order")
            await call(session, "add_to_cart", dish_id="D0001")
            assert (
                await session.call_tool(
                    "place_order", {"confirmation_id": stale["confirmation_id"]}
                )
            ).is_error
            preview = await call(session, "preview_order")
            first = {"confirmation_id": preview["confirmation_id"]}
            again = await call(session, "place_order", **first)
            assert again["status"] == "reconfirmation_required" and not again.get(
                "order_id"
            )
            assert again["confirmation_id"] != first["confirmation_id"]
            assert (await session.call_tool("place_order", first)).is_error
            assert (await call(session, "view_cart"))["total"] == 2058
            placed = await call(
                session, "place_order", confirmation_id=again["confirmation_id"]
            )
            assert placed["status"] == "PLACED" and placed["order_id"]

    client.portal.call(checkout)
