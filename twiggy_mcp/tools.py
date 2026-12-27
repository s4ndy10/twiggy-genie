from datetime import datetime
from typing import Annotated, Literal

import httpx2
from mcp.server import MCPServer
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

from twiggy.cart import CartView, Quantity
from twiggy.catalogue import Menu
from twiggy.orders import OrderView, Preview, Summary
from twiggy.profiles import Allergens, Budget, Diet

READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
DESTRUCTIVE = ToolAnnotations(
    readOnlyHint=False, destructiveHint=True, openWorldHint=False
)
DishID = Annotated[str, Field(pattern=r"^D[0-9]{4}$")]
OrderID = Annotated[int, Field(strict=True, gt=0, le=2_147_483_647)]


class CheckoutResult(Summary):
    """Flat MCP output for either a placed order or a second approval request."""

    status: Literal["PLACED", "reconfirmation_required"]
    order_id: int | None = None
    placed_at: datetime | None = None
    confirmation_id: str | None = None
    expires_at: datetime | None = None


class SearchResults(BaseModel):
    restaurants: list[Menu]
    total_matches: int


def register_tools(server: MCPServer, transport: httpx2.ASGITransport) -> None:
    async def commerce(method: str, path: str, **kwargs):
        access = get_access_token()
        if access is None:
            raise ToolError("Authentication required")
        async with httpx2.AsyncClient(
            transport=transport,
            base_url="http://twiggy",
            headers={"Authorization": f"Bearer {access.token}"},
        ) as client:
            response = await client.request(method, path, **kwargs)
        if response.is_error:
            detail = response.json().get("detail")
            raise ToolError(detail if isinstance(detail, str) else "Invalid request")
        return response.json()

    @server.tool(annotations=READ_ONLY)
    async def search_restaurants(
        q: Annotated[str, Field(max_length=100)] = "",
        cuisine: str | None = None,
        diet: Diet | None = None,
        allergens: Allergens | None = None,
        min_rating: Annotated[float, Field(ge=0, le=5)] = 0,
        max_price: Annotated[int, Field(gt=0)] | None = None,
        max_eta: Annotated[int, Field(gt=0)] | None = None,
        min_spice: Annotated[int, Field(ge=0, le=5)] = 0,
        max_spice: Annotated[int, Field(ge=0, le=5)] = 5,
        open_only: bool = True,
        sort_by: Literal["rating", "price", "eta"] = "rating",
        limit: Annotated[int, Field(ge=1, le=20)] = 5,
    ) -> SearchResults:
        """Find restaurants in the user's city, with up to three matching dishes each.

        Use q for a dish or restaurant name. Known dish terms match dish names
        only, even when no eligible dish is available in the user's city.
        Use a restaurant's full name to search for that restaurant.
        max_price is rupees per dish, max_eta
        is minutes, min_rating is the restaurant rating. Allergens are exclusions.
        Use dairy, peanut, tree_nut, egg, soy, gluten and shellfish as written.
        Do not expand an allergen into ingredients or omit an unknown exclusion.
        Profile limits always apply. Use get_menu for the full eligible menu.
        """
        filters = {
            "q": q,
            "cuisine": cuisine,
            "diet": diet,
            "allergens": allergens,
            "min_rating": min_rating,
            "max_price": max_price,
            "max_eta": max_eta,
            "min_spice": min_spice,
            "max_spice": max_spice,
            "open_only": open_only,
            "sort_by": sort_by,
        }
        rows = await commerce(
            "GET",
            "/api/restaurants",
            params={k: v for k, v in filters.items() if v is not None},
        )
        matches = rows[:limit]
        for row in matches:
            row["dishes"] = row["dishes"][:3]
        return SearchResults(restaurants=matches, total_matches=len(rows))

    @server.tool(annotations=READ_ONLY)
    async def get_menu(
        restaurant_id: Annotated[str, Field(pattern=r"^R[0-9]{3}$")],
    ) -> Menu:
        """Get dishes matching the user's profile for a restaurant ID such as R001.

        Includes prices in rupees, allergens, spice levels and ETA in minutes.
        Check is_open before ordering.
        """
        row = await commerce("GET", f"/api/restaurants/{restaurant_id}/menu")
        return Menu.model_validate(row)

    @server.tool(annotations=READ_ONLY)
    async def view_cart() -> CartView:
        """Read the current user's cart, quantities, total, budget, ETA and any issue."""
        return CartView.model_validate(await commerce("GET", "/api/cart"))

    @server.tool(annotations=ToolAnnotations(readOnlyHint=False, openWorldHint=False))
    async def add_to_cart(
        dish_id: DishID,
        quantity: Quantity = 1,
        operation: Literal["add", "set", "replace", "remove"] = "add",
        replace_dish_id: DishID | None = None,
        max_total: Budget | None = None,
    ) -> CartView:
        """Edit the authenticated user's cart and return the updated cart.

        add increments quantity; set specifies the exact quantity. For replace,
        dish_id is the new dish and replace_dish_id is the old line to remove.
        remove deletes the whole line; supply only dish_id and operation.
        Pass the user's spending limit in rupees as max_total on adds or edits.
        Never retry an uncertain addition without checking view_cart first.
        """
        if (operation == "replace") != (replace_dish_id is not None):
            raise ToolError(
                "replace_dish_id is required for replace and invalid otherwise"
            )
        path = f"/api/cart/items/{dish_id}"
        if operation == "remove":
            if quantity != 1 or max_total is not None:
                raise ToolError("Remove takes only dish_id and operation")
            result = await commerce("DELETE", path)
        elif operation == "set":
            result = await commerce(
                "PATCH", path, json={"quantity": quantity, "max_total": max_total}
            )
        else:
            result = await commerce(
                "POST",
                "/api/cart/items",
                json={
                    "dish_id": dish_id,
                    "quantity": quantity,
                    "replace_dish_id": replace_dish_id,
                    "max_total": max_total,
                },
            )
        return CartView.model_validate(result)

    @server.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False, destructiveHint=False, openWorldHint=False
        )
    )
    async def preview_order() -> Preview:
        """Validate the cart and return a five-minute confirmation ID without ordering.

        Show items, total, delivery location and ETA. Wait for a new explicit yes
        before calling place_order. Preview again after any cart or profile edit.
        """
        return Preview.model_validate(await commerce("POST", "/api/orders/preview"))

    @server.tool(annotations=DESTRUCTIVE)
    async def place_order(
        confirmation_id: Annotated[str, Field(min_length=1, max_length=128)],
    ) -> CheckoutResult:
        """Submit a single-use confirmation ID only after explicit user approval.

        Only PLACED means success. For reconfirmation_required, show the total
        again and wait for another yes before submitting the new ID.
        """
        result = await commerce(
            "POST", "/api/orders", json={"confirmation_id": confirmation_id}
        )
        return CheckoutResult.model_validate(result)

    @server.tool(annotations=READ_ONLY)
    async def track_order(order_id: OrderID) -> OrderView:
        """Get the authenticated user's order details, current status and cancellation eligibility."""
        return OrderView.model_validate(
            await commerce("GET", f"/api/orders/{order_id}")
        )

    @server.tool(annotations=DESTRUCTIVE)
    async def cancel_order(order_id: OrderID) -> OrderView:
        """Cancel an order only on explicit user request, while PLACED or ACCEPTED."""
        return OrderView.model_validate(
            await commerce("POST", f"/api/orders/{order_id}/cancel")
        )
