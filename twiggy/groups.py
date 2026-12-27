"""Invited friends contribute to a basket; only its host can start checkout."""

import secrets
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from twiggy.auth import CurrentUser, Database, token_digest
from twiggy.cart import load_cart, save_cart, SetQuantity
from twiggy.catalogue import get_menu
from twiggy.guardrails import check_allergens, diet_allows, require_profile
from twiggy.models import CartItem, Dish, Group, GroupItem, GroupMember, User

router = APIRouter(prefix="/api/groups", tags=["Group orders"])


class CreateGroup(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=40)
    restaurant_id: str = Field(pattern=r"^R\d{3}$")
    budget: int = Field(strict=True, gt=0, le=100_000)


class JoinGroup(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    invite: str = Field(min_length=20, max_length=128)
    name: str = Field(min_length=1, max_length=40)


class EditGroup(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dish_id: str = Field(pattern=r"^D\d{4}$")
    quantity: int = Field(strict=True, ge=0, le=99)
    version: int = Field(strict=True, ge=0)


class GroupVersion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(strict=True, ge=0)


def rules_for(user):
    require_profile(user)
    check_allergens(set(user.allergens))
    return {"diet": user.diet, "allergens": list(user.allergens)}


def permits(dish, rules):
    return diet_allows(rules["diet"], dish) and not set(rules["allergens"]).intersection(
        dish.allergens
    )


def load_group(db, group_id, user, *, write=False, joining=False):
    group = db.get(Group, group_id)
    if not group:
        raise HTTPException(404, "Group not found")
    if write:
        # Every write shares the host's user lock with cart/profile/checkout.
        owner = db.get(User, group.owner_id)
        db.refresh(owner, with_for_update=True)
        db.refresh(group)
    if not joining and not any(m.user_id == user.id for m in group.members):
        raise HTTPException(404, "Group not found")
    if write and (group.status != "OPEN" or group.expires_at <= datetime.now(UTC)):
        raise HTTPException(409, "This group is closed or has been handed to the host")
    return group


def check_version(group, version):
    if version != group.version:
        raise HTTPException(409, "The group changed. Refresh and review before trying again.")


def validate_group(group, owner):
    live_rules = rules_for(owner)
    total = 0
    for item in group.items:
        dish = item.dish
        if dish.restaurant_id != group.restaurant_id:
            raise HTTPException(409, "Choose a dish from this group's restaurant")
        if not dish.restaurant.is_open or dish.restaurant.city != owner.city:
            raise HTTPException(409, "Restaurant is closed or outside the host's city")
        if not permits(dish, live_rules) or any(
            not permits(dish, member.rules) for member in group.members
        ):
            raise HTTPException(409, "Dish conflicts with a group member's diet or allergens")
        total += dish.price * item.quantity
    if total > min(group.budget, owner.budget):
        raise HTTPException(409, "Shared basket exceeds the group or host budget")


def group_view(db, group, user):
    owner = db.get(User, group.owner_id)
    issue = None
    try:
        validate_group(group, owner)
    except HTTPException as exc:
        issue = exc.detail
    menu = get_menu(group.restaurant_id, owner, db)
    names = {m.user_id: m.name for m in group.members}
    dishes = [
        d for d in menu.dishes
        if d.price <= min(group.budget, owner.budget)
        and all(permits(d, m.rules) for m in group.members)
    ]
    return {
        "id": group.id, "title": group.title, "version": group.version,
        "status": "EXPIRED" if group.status == "OPEN" and group.expires_at <= datetime.now(UTC) else group.status,
        "is_host": user.id == group.owner_id,
        "city": owner.city, "budget": min(group.budget, owner.budget),
        "restaurant": menu.name, "menu": dishes, "issue": issue,
        "members": [
            {"name": m.name, "is_you": m.user_id == user.id, **m.rules}
            for m in group.members
        ],
        "items": [
            {
                "dish_id": i.dish_id, "name": i.dish.name, "quantity": i.quantity,
                "price": i.dish.price, "subtotal": i.quantity * i.dish.price,
                "member": names[i.user_id], "is_yours": i.user_id == user.id,
            }
            for i in sorted(group.items, key=lambda i: (i.user_id, i.dish_id))
        ],
        "total": sum(i.quantity * i.dish.price for i in group.items),
    }


@router.get("")
def list_groups(user: CurrentUser, db: Database):
    rows = db.scalars(
        select(Group).join(GroupMember).where(GroupMember.user_id == user.id)
        .order_by(Group.expires_at.desc()).limit(20)
    )
    return [{"id": g.id, "title": g.title, "status": g.status} for g in rows]


@router.post("", status_code=201)
def create_group(body: CreateGroup, user: CurrentUser, db: Database):
    db.refresh(user, with_for_update=True)
    rules = rules_for(user)
    menu = get_menu(body.restaurant_id, user, db)
    if not menu.is_open or not menu.dishes:
        raise HTTPException(409, "Choose an open restaurant with eligible dishes")
    if body.budget > user.budget:
        raise HTTPException(409, "Increase your profile budget before creating this group")
    invite = secrets.token_urlsafe(32)
    group = Group(
        id=str(uuid4()), owner_id=user.id, title=body.title,
        restaurant_id=body.restaurant_id, budget=body.budget,
        invite_hash=token_digest(invite), version=0, status="OPEN",
        expires_at=datetime.now(UTC) + timedelta(hours=24),
        members=[GroupMember(user_id=user.id, name=body.name, rules=rules)],
    )
    db.add(group)
    db.flush()
    result = group_view(db, group, user)
    db.commit()
    return {**result, "invite": invite}


@router.post("/join")
def join_group(body: JoinGroup, user: CurrentUser, db: Database):
    found = db.scalar(select(Group).where(Group.invite_hash == token_digest(body.invite)))
    if not found:
        raise HTTPException(404, "Invalid invitation")
    group = load_group(db, found.id, user, write=True, joining=True)
    if not any(m.user_id == user.id for m in group.members):
        if len(group.members) >= 20:
            raise HTTPException(409, "This group is full")
        group.members.append(
            GroupMember(user_id=user.id, name=body.name, rules=rules_for(user))
        )
        with db.no_autoflush:
            validate_group(group, db.get(User, group.owner_id))
        group.version += 1
    db.flush()
    result = group_view(db, group, user)
    db.commit()
    return result


@router.get("/{group_id}")
def read_group(group_id: str, user: CurrentUser, db: Database):
    return group_view(db, load_group(db, group_id, user), user)


@router.put("/{group_id}/items")
def edit_group(group_id: str, body: EditGroup, user: CurrentUser, db: Database):
    group = load_group(db, group_id, user, write=True)
    check_version(group, body.version)
    item = next(
        (i for i in group.items if i.user_id == user.id and i.dish_id == body.dish_id),
        None,
    )
    if body.quantity == 0:
        if not item:
            raise HTTPException(404, "This is not your contribution")
        group.items.remove(item)
    else:
        dish = db.get(Dish, body.dish_id)
        if not dish:
            raise HTTPException(404, "Dish not found")
        if item:
            item.quantity = body.quantity
        else:
            group.items.append(
                GroupItem(user_id=user.id, dish_id=dish.id, dish=dish, quantity=body.quantity)
            )
        with db.no_autoflush:
            validate_group(group, db.get(User, group.owner_id))
    group.version += 1
    db.flush()
    result = group_view(db, group, user)
    db.commit()
    return result


@router.post("/{group_id}/checkout")
def handoff(group_id: str, body: GroupVersion, user: CurrentUser, db: Database):
    group = load_group(db, group_id, user, write=True)
    if user.id != group.owner_id:
        raise HTTPException(403, "Only the host can start checkout")
    check_version(group, body.version)
    if not group.items:
        raise HTTPException(409, "The group basket is empty")
    validate_group(group, user)
    cart = load_cart(db, user)
    if cart.items:
        raise HTTPException(409, "Your personal cart must be empty before group checkout")
    quantities = {}
    for item in group.items:
        quantities[item.dish_id] = quantities.get(item.dish_id, 0) + item.quantity
    cart.items = [
        CartItem(dish_id=dish_id, dish=db.get(Dish, dish_id), quantity=quantity)
        for dish_id, quantity in quantities.items()
    ]
    cart.group_rules = [m.rules for m in group.members]
    group.status = "CHECKOUT"
    group.version += 1
    # This commits the locked group and host cart together. It places no order.
    return save_cart(db, user, cart, SetQuantity(quantity=1, max_total=group.budget))
