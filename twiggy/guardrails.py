from fastapi import HTTPException

from twiggy.models import Dish, User

KNOWN_ALLERGENS = {"peanut", "tree_nut", "dairy", "gluten", "soy", "egg", "shellfish"}


def require_profile(user: User) -> None:
    if not user.city or not user.diet:
        raise HTTPException(422, "Set your city and diet in your profile first")


def check_allergens(allergens: set[str]) -> None:
    if allergens - KNOWN_ALLERGENS:
        raise HTTPException(422, "The catalogue cannot verify all requested allergens")


def diet_allows(diet: str, dish: Dish) -> bool:
    if diet == "jain":
        return dish.veg_type == "veg" and dish.jain_friendly
    if diet == "veg":
        return dish.veg_type == "veg"
    if diet == "eggetarian":
        return dish.veg_type in {"veg", "egg"}
    return diet == "nonveg"
