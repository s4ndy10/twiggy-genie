from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from twiggy.auth import CurrentUser, Database
from twiggy.catalogue import travel_minutes
from twiggy.guardrails import KNOWN_ALLERGENS, diet_allows, require_profile
from twiggy.models import Cart, CartItem, Dish, User
from twiggy.profiles import Budget

router = APIRouter(prefix="/api/cart", tags=["Cart"])
Quantity = Annotated[int, Field(strict=True, gt=0, le=2_147_483_647)]


class SetQuantity(BaseModel):
    model_config = ConfigDict(extra="forbid")
    quantity: Quantity
    max_total: Budget | None = None


class AddItem(SetQuantity):
    dish_id: str
    quantity: Quantity = 1
    replace_dish_id: str | None = None


class LineItem(BaseModel):
    dish_id: str
    name: str
    price: int
    quantity: int
    subtotal: int


class CartView(BaseModel):
    version: int
    restaurant_id: str | None
    restaurant_name: str | None
    items: list[LineItem]
    total: int
    budget: int
    eta_minutes: int | None
    issue: str | None


def load_cart(db: Session, user: User) -> Cart:
    # Lock the owner even on the first edit, before a cart row exists.
    db.refresh(user, with_for_update=True)
    return db.get(Cart, user.id) or Cart(user_id=user.id, version=0)


def find_item(cart: Cart, dish_id: str) -> CartItem:
    for item in cart.items:
        if item.dish_id == dish_id:
            return item
    raise HTTPException(404, "Dish not in cart")


def cart_issue(user: User, cart: Cart, total: int, budget: int) -> str | None:
    if not cart.items:
        return None
    restaurant = cart.items[0].dish.restaurant
    if restaurant.city != user.city.title():
        return "Restaurant is outside your city"
    if not restaurant.is_open:
        return "Restaurant is closed"
    if set(user.allergens) - KNOWN_ALLERGENS:
        return "The catalogue cannot verify all requested allergens"
    for item in cart.items:
        dish = item.dish
        if dish.restaurant_id != restaurant.id:
            return "Clear the cart before switching restaurants"
        if not diet_allows(user.diet, dish):
            return "Dish conflicts with your diet"
        if set(user.allergens).intersection(dish.allergens):
            return "Dish contains an allergen"
        for rules in cart.group_rules or []:
            if not diet_allows(rules["diet"], dish):
                return "Dish conflicts with a group member's diet"
            if set(rules["allergens"]).intersection(dish.allergens):
                return "Dish contains a group member's allergen"
    if total > budget:
        return f"Cart total ₹{total} exceeds your ₹{budget} budget"
    return None


def summarize(user: User, cart: Cart) -> CartView:
    items = [
        LineItem(
            dish_id=item.dish_id,
            name=item.dish.name,
            price=item.dish.price,
            quantity=item.quantity,
            subtotal=item.quantity * item.dish.price,
        )
        for item in sorted(cart.items, key=lambda item: item.dish_id)
    ]
    total = sum(item.subtotal for item in items)
    budget = min(user.budget, cart.max_total or user.budget)
    restaurant = cart.items[0].dish.restaurant if items else None
    eta = None
    if restaurant and restaurant.city == (user.city or "").title():
        eta = travel_minutes(user, restaurant) + max(
            item.dish.prep_minutes for item in cart.items
        )
    return CartView(
        version=cart.version,
        restaurant_id=restaurant.id if restaurant else None,
        restaurant_name=restaurant.name if restaurant else None,
        items=items,
        total=total,
        budget=budget,
        eta_minutes=eta,
        issue=cart_issue(user, cart, total, budget),
    )


def save_cart(
    db: Session, user: User, cart: Cart, edit: SetQuantity | None = None
) -> CartView:
    if not cart.items:
        cart.max_total = None
        cart.group_rules = None
    elif edit and edit.max_total is not None:
        cart.max_total = min(cart.max_total or edit.max_total, edit.max_total)
    cart.version += 1
    with db.no_autoflush:
        view = summarize(user, cart)
    # Removals must remain possible even if the profile now conflicts with other items.
    if edit and view.issue:
        raise HTTPException(409, view.issue)
    db.add(cart)
    db.commit()
    return view


@router.get("")
def view_cart(user: CurrentUser, db: Database) -> CartView:
    return summarize(user, load_cart(db, user))


@router.post("/items")
def add_item(edit: AddItem, user: CurrentUser, db: Database) -> CartView:
    cart = load_cart(db, user)
    require_profile(user)
    dish = db.get(Dish, edit.dish_id)
    if not dish:
        raise HTTPException(404, "Dish not found")
    if edit.replace_dish_id is not None:
        previous = find_item(cart, edit.replace_dish_id)
        if previous.dish.restaurant_id != dish.restaurant_id:
            raise HTTPException(409, "Clear the cart before switching restaurants")
        cart.items.remove(previous)
    for item in cart.items:
        if item.dish_id == dish.id:
            item.quantity += edit.quantity
            break
    else:
        cart.items.append(CartItem(dish=dish, dish_id=dish.id, quantity=edit.quantity))
    return save_cart(db, user, cart, edit)


@router.patch("/items/{dish_id}")
def set_quantity(
    dish_id: str, edit: SetQuantity, user: CurrentUser, db: Database
) -> CartView:
    cart = load_cart(db, user)
    require_profile(user)
    find_item(cart, dish_id).quantity = edit.quantity
    return save_cart(db, user, cart, edit)


@router.delete("/items/{dish_id}")
def remove_item(dish_id: str, user: CurrentUser, db: Database) -> CartView:
    cart = load_cart(db, user)
    cart.items.remove(find_item(cart, dish_id))
    return save_cart(db, user, cart)


@router.delete("")
def clear_cart(user: CurrentUser, db: Database) -> CartView:
    cart = load_cart(db, user)
    cart.items.clear()
    return save_cart(db, user, cart)
