import secrets
from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from twiggy.auth import CurrentUser, Database, token_digest
from twiggy.cart import CartView, LineItem, load_cart, summarize
from twiggy.guardrails import require_profile
from twiggy.models import Cart, Order, OrderConfirmation, OrderItem, User

router = APIRouter(prefix="/api/orders", tags=["Orders"])
CONFIRMATION_TTL = timedelta(minutes=5)
HIGH_VALUE_LIMIT = 2000
CANCELLABLE = {"PLACED", "ACCEPTED"}


class Summary(BaseModel):
    cart: CartView
    city: str
    address: str | None


class Preview(Summary):
    confirmation_id: str
    expires_at: datetime
    status: Literal["confirmation_required", "reconfirmation_required"]


class Approval(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmation_id: str = Field(min_length=1, max_length=128)


class PlacedOrder(Summary):
    order_id: int
    placed_at: datetime
    status: Literal["PLACED"] = "PLACED"


def checkout_summary(user: User, cart: Cart) -> Summary:
    require_profile(user)
    view = summarize(user, cart)
    if not view.items:
        raise HTTPException(409, "Cart is empty")
    if view.issue:
        raise HTTPException(409, view.issue)
    return Summary(cart=view, city=user.city, address=user.address)


def issue_confirmation(
    db: Session, user: User, summary: Summary, *, second_stage: bool = False
) -> Preview:
    token = secrets.token_urlsafe(32)
    expires_at = datetime.now(UTC) + CONFIRMATION_TTL
    db.add(
        OrderConfirmation(
            token_hash=token_digest(token),
            user_id=user.id,
            snapshot=summary.model_dump(mode="json"),
            expires_at=expires_at,
            second_stage=second_stage,
        )
    )
    return Preview(
        **summary.model_dump(),
        confirmation_id=token,
        expires_at=expires_at,
        status="reconfirmation_required" if second_stage else "confirmation_required",
    )


@router.post("/preview")
def preview_order(user: CurrentUser, db: Database) -> Preview:
    cart = load_cart(db, user)
    preview = issue_confirmation(db, user, checkout_summary(user, cart))
    db.commit()
    return preview


@router.post("")
def place_order(
    approval: Approval, user: CurrentUser, db: Database
) -> PlacedOrder | Preview:
    # Take the same owner lock as cart and profile edits before reading the snapshot.
    cart = load_cart(db, user)
    confirmation = db.scalar(
        select(OrderConfirmation).where(
            OrderConfirmation.token_hash == token_digest(approval.confirmation_id),
            OrderConfirmation.user_id == user.id,
        )
    )
    now = datetime.now(UTC)
    if not confirmation or confirmation.consumed_at or confirmation.expires_at <= now:
        raise HTTPException(409, "Invalid, expired or used confirmation")

    summary = checkout_summary(user, cart)
    if summary.model_dump(mode="json") != confirmation.snapshot:
        raise HTTPException(409, "Order changed; request a new preview")

    confirmation.consumed_at = now
    view = summary.cart
    if view.total > HIGH_VALUE_LIMIT and not confirmation.second_stage:
        preview = issue_confirmation(db, user, summary, second_stage=True)
        db.commit()
        return preview

    order = Order(
        user_id=user.id,
        confirmation_hash=confirmation.token_hash,
        restaurant_id=view.restaurant_id,
        total=view.total,
        city=summary.city,
        address=summary.address,
        eta_minutes=view.eta_minutes,
        status="PLACED",
        placed_at=now,
        items=[
            OrderItem(
                dish_id=line.dish_id,
                name=line.name,
                price=line.price,
                quantity=line.quantity,
            )
            for line in view.items
        ],
    )
    db.add(order)
    cart.items.clear()
    cart.max_total = None
    cart.group_rules = None
    cart.version += 1
    db.flush()
    result = PlacedOrder(**summary.model_dump(), order_id=order.id, placed_at=now)
    db.commit()
    return result


OrderStatus = Literal[
    "PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED", "CANCELLED"
]


class OrderView(BaseModel):
    order_id: int
    status: OrderStatus
    can_cancel: bool
    placed_at: datetime
    restaurant_id: str
    items: list[LineItem]
    total: int
    city: str
    address: str | None
    eta_minutes: int


def order_status(order: Order, now: datetime) -> OrderStatus:
    # Only cancellation interrupts the timeline. No worker or polling writes needed.
    if order.status == "CANCELLED":
        return "CANCELLED"
    elapsed = (now - order.placed_at).total_seconds()
    if elapsed >= 90:
        return "DELIVERED"
    if elapsed >= 60:
        return "OUT_FOR_DELIVERY"
    if elapsed >= 30:
        return "PREPARING"
    if elapsed >= 15:
        return "ACCEPTED"
    return "PLACED"


def order_view(order: Order, now: datetime) -> OrderView:
    status = order_status(order, now)
    return OrderView(
        order_id=order.id,
        status=status,
        can_cancel=status in CANCELLABLE,
        placed_at=order.placed_at,
        restaurant_id=order.restaurant_id,
        items=[
            LineItem(
                dish_id=item.dish_id,
                name=item.name,
                quantity=item.quantity,
                price=item.price,
                subtotal=item.price * item.quantity,
            )
            for item in sorted(order.items, key=lambda item: item.dish_id)
        ],
        total=order.total,
        city=order.city,
        address=order.address,
        eta_minutes=order.eta_minutes,
    )


def owned_order(db: Session, user: User, order_id: int, *, lock: bool = False) -> Order:
    query = select(Order).where(Order.id == order_id, Order.user_id == user.id)
    if lock:
        query = query.with_for_update()
    order = db.scalar(query)
    if order is None:
        raise HTTPException(404, "Order not found")
    return order


@router.get("")
def order_history(user: CurrentUser, db: Database) -> list[OrderView]:
    query = (
        select(Order)
        .where(Order.user_id == user.id)
        .options(selectinload(Order.items))
        .order_by(Order.placed_at.desc(), Order.id.desc())
    )
    now = datetime.now(UTC)
    return [order_view(order, now) for order in db.scalars(query)]


@router.get("/{order_id}")
def track_order(order_id: int, user: CurrentUser, db: Database) -> OrderView:
    order = owned_order(db, user, order_id)
    return order_view(order, datetime.now(UTC))


@router.post("/{order_id}/cancel")
def cancel_order(order_id: int, user: CurrentUser, db: Database) -> OrderView:
    order = owned_order(db, user, order_id, lock=True)
    now = datetime.now(UTC)
    if order_status(order, now) not in CANCELLABLE:
        raise HTTPException(409, "Only placed or accepted orders can be cancelled")
    order.status = "CANCELLED"
    result = order_view(order, now)
    db.commit()
    return result
