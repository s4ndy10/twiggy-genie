"""Check the deployed HTTP boundary with a fresh guest and the official MCP client."""

import argparse
import asyncio

import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def smoke(base: str) -> None:
    async with httpx2.AsyncClient(timeout=30) as http:
        (await http.get(base + "/health/db")).raise_for_status()
        if (await http.post(base + "/mcp")).status_code != 401:
            raise RuntimeError("Expected /mcp to require authentication")
        profile = {
            "city": "Bengaluru",
            "diet": "veg",
            "allergens": ["peanut"],
            "budget": 500,
        }
        response = await http.post(base + "/api/eval/token", json=profile)
        token = response.raise_for_status().json()["token"]
        http.headers["Authorization"] = "Bearer " + token
        async with (
            streamable_http_client(base + "/mcp", http_client=http) as streams,
            ClientSession(*streams, read_timeout_seconds=30) as session,
        ):
            await session.initialize()
            tools = (await session.list_tools()).tools
            expected = {
                "search_restaurants",
                "get_menu",
                "view_cart",
                "add_to_cart",
                "preview_order",
                "place_order",
                "track_order",
                "cancel_order",
            }
            if {t.name for t in tools} != expected or not all(
                t.input_schema and t.output_schema for t in tools
            ):
                raise RuntimeError("MCP tool contract mismatch")
            result = await session.call_tool("get_menu", {"restaurant_id": "R001"})
            if result.is_error or not any(
                d["id"] == "D0001" for d in result.structured_content["dishes"]
            ):
                raise RuntimeError("Seeded menu unavailable")
        (await http.post(base + "/api/auth/logout")).raise_for_status()
        print("OK: database, authentication, eight typed tools, R001/D0001, logout")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base_url", nargs="?", default="http://127.0.0.1:8000")
    asyncio.run(smoke(parser.parse_args().base_url.rstrip("/")))
