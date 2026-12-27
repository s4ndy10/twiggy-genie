from math import asin, ceil, cos, radians, sin, sqrt
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from twiggy.auth import CurrentUser, Database
from twiggy.guardrails import check_allergens, diet_allows, require_profile
from twiggy.models import Dish, Restaurant, User
from twiggy.profiles import Allergens, Diet, normalize_allergens

router = APIRouter(prefix="/api/restaurants", tags=["Catalogue"])

CITY_CENTRES = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867),
    "Chennai": (13.0827, 80.2707),
    "Pune": (18.5204, 73.8567),
}


def travel_minutes(user: User, restaurant: Restaurant) -> int:
    if user.lat is not None and user.lng is not None:
        lat, lng = user.lat, user.lng
    else:
        lat, lng = CITY_CENTRES[restaurant.city]
    # Haversine distance on a sphere, assuming 25 km/h for delivery.
    a = sin(radians(restaurant.lat - lat) / 2) ** 2 + (
        cos(radians(lat))
        * cos(radians(restaurant.lat))
        * sin(radians(restaurant.lng - lng) / 2) ** 2
    )
    km = 2 * 6371 * asin(min(1, sqrt(a)))
    return ceil(km * 60 / 25)


class Filters(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    q: str = Field(default="", max_length=100)
    cuisine: str | None = None
    diet: Diet | None = None
    allergens: Allergens = Field(default_factory=list)
    min_rating: float = Field(default=0, ge=0, le=5)
    max_price: int | None = Field(default=None, gt=0)
    max_eta: int | None = Field(default=None, gt=0)
    min_spice: int = Field(default=0, ge=0, le=5)
    max_spice: int = Field(default=5, ge=0, le=5)
    open_only: bool = True
    sort_by: Literal["rating", "price", "eta"] = "rating"

    @field_validator("allergens")
    @classmethod
    def normalize(cls, values: list[str]) -> list[str]:
        return normalize_allergens(values)


class MenuItem(BaseModel):
    id: str
    name: str
    price: int
    veg_type: str
    jain_friendly: bool
    allergens: list[str]
    spice_level: int
    rating: float
    prep_minutes: int
    eta_minutes: int


class Menu(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    rating: float
    is_open: bool
    dishes: list[MenuItem]


def matching_menu(
    restaurant: Restaurant, user: User, filters: Filters, *, dish_query: bool = False
) -> Menu:
    travel = travel_minutes(user, restaurant)
    excluded = set(user.allergens) | set(filters.allergens)
    check_allergens(excluded)
    budget = min(user.budget, filters.max_price or user.budget)
    query = filters.q.casefold()
    restaurant_matches = not dish_query and query in restaurant.name.casefold()
    items = []
    for dish in restaurant.dishes:
        eta = dish.prep_minutes + travel
        if not restaurant_matches and query not in dish.name.casefold():
            continue
        if not diet_allows(user.diet, dish) or excluded.intersection(dish.allergens):
            continue
        if filters.diet and not diet_allows(filters.diet, dish):
            continue
        if dish.price > budget or (filters.max_eta and eta > filters.max_eta):
            continue
        if not filters.min_spice <= dish.spice_level <= filters.max_spice:
            continue
        items.append(
            MenuItem(
                id=dish.id,
                name=dish.name,
                price=dish.price,
                veg_type=dish.veg_type,
                jain_friendly=dish.jain_friendly,
                allergens=dish.allergens,
                spice_level=dish.spice_level,
                rating=dish.rating,
                prep_minutes=dish.prep_minutes,
                eta_minutes=eta,
            )
        )
    items.sort(key=lambda item: (dish_rank(item, filters.sort_by), item.id))
    return Menu(
        id=restaurant.id,
        name=restaurant.name,
        city=restaurant.city,
        cuisine=restaurant.cuisine,
        rating=restaurant.rating,
        is_open=restaurant.is_open,
        dishes=items,
    )


def dish_rank(item: MenuItem, sort_by: str) -> float:
    if sort_by == "price":
        return item.price
    if sort_by == "eta":
        return item.eta_minutes
    return -item.rating


@router.get("")
def search_restaurants(
    user: CurrentUser, db: Database, filters: Annotated[Filters, Query()]
) -> list[Menu]:
    require_profile(user)
    query = (
        select(Restaurant)
        .where(
            Restaurant.city == user.city.title(),
            Restaurant.rating >= filters.min_rating,
        )
        .options(selectinload(Restaurant.dishes))
    )
    if filters.open_only:
        query = query.where(Restaurant.is_open)
    if filters.cuisine:
        query = query.where(Restaurant.cuisine.ilike(filters.cuisine))
    # A known dish term must not match unrelated food merely because a
    # restaurant is named "Biryani Express" or "Dosa Corner". Resolve against
    # the whole catalogue before city/diet/budget filtering, so unavailable
    # dishes produce no matches rather than silently changing the request.
    dish_query = bool(filters.q) and db.scalar(
        select(Dish.id).where(Dish.name.icontains(filters.q, autoescape=True)).limit(1)
    ) is not None
    results = []
    for restaurant in db.scalars(query):
        menu = matching_menu(restaurant, user, filters, dish_query=dish_query)
        if menu.dishes:
            results.append(menu)
    results.sort(
        key=lambda menu: (
            -menu.rating
            if filters.sort_by == "rating"
            else dish_rank(menu.dishes[0], filters.sort_by),
            menu.id,
        )
    )
    return results


@router.get("/{restaurant_id}/menu")
def get_menu(restaurant_id: str, user: CurrentUser, db: Database) -> Menu:
    require_profile(user)
    restaurant = db.get(Restaurant, restaurant_id)
    if not restaurant or restaurant.city != user.city.title():
        raise HTTPException(404, "Restaurant not found in your city")
    return matching_menu(restaurant, user, Filters())
