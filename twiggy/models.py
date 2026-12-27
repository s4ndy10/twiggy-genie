from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class ChatState(Base):
    __tablename__ = "chat_states"

    token_hash: Mapped[str] = mapped_column(
        ForeignKey("sessions.token_hash", ondelete="CASCADE"), primary_key=True
    )
    state: Mapped[dict] = mapped_column(JSONB)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "(email IS NULL) = (password_hash IS NULL)", name="paired_credentials"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # Evaluation users have no password login.
    email: Mapped[str | None] = mapped_column(unique=True)
    password_hash: Mapped[str | None]
    city: Mapped[str | None]
    address: Mapped[str | None]
    lat: Mapped[float | None]
    lng: Mapped[float | None]
    diet: Mapped[str | None]
    allergens: Mapped[list[str]] = mapped_column(ARRAY(String), server_default="{}")
    budget: Mapped[int] = mapped_column(server_default="500")


class AuthSession(Base):
    __tablename__ = "sessions"

    token_hash: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    user: Mapped[User] = relationship()


class Restaurant(Base):
    __tablename__ = "restaurants"
    __table_args__ = (
        CheckConstraint("lat BETWEEN -90 AND 90", name="restaurant_latitude"),
        CheckConstraint("lng BETWEEN -180 AND 180", name="restaurant_longitude"),
        CheckConstraint("rating BETWEEN 0 AND 5", name="restaurant_rating"),
        CheckConstraint("price_band BETWEEN 1 AND 4", name="restaurant_price_band"),
    )

    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    city: Mapped[str] = mapped_column(index=True)
    cuisine: Mapped[str]
    description: Mapped[str]
    lat: Mapped[float]
    lng: Mapped[float]
    rating: Mapped[float]
    open_hours: Mapped[str]
    is_open: Mapped[bool]
    price_band: Mapped[int]

    dishes: Mapped[list[Dish]] = relationship(back_populates="restaurant")


class Dish(Base):
    __tablename__ = "dishes"
    __table_args__ = (
        CheckConstraint("veg_type IN ('veg', 'egg', 'nonveg')", name="dish_veg_type"),
        CheckConstraint("spice_level BETWEEN 0 AND 5", name="dish_spice_level"),
        CheckConstraint("price > 0", name="dish_price"),
        CheckConstraint("prep_minutes > 0", name="dish_prep_minutes"),
        CheckConstraint("rating BETWEEN 0 AND 5", name="dish_rating"),
    )

    id: Mapped[str] = mapped_column(primary_key=True)
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), index=True)
    name: Mapped[str]
    veg_type: Mapped[str]
    jain_friendly: Mapped[bool]
    spice_level: Mapped[int]
    allergens: Mapped[list[str]] = mapped_column(ARRAY(String))
    price: Mapped[int]
    prep_minutes: Mapped[int]
    rating: Mapped[float]

    restaurant: Mapped[Restaurant] = relationship(back_populates="dishes")


class Cart(Base):
    __tablename__ = "carts"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    version: Mapped[int] = mapped_column(default=0)
    max_total: Mapped[int | None]
    group_rules: Mapped[list[dict] | None] = mapped_column(JSONB)
    items: Mapped[list[CartItem]] = relationship(
        cascade="all, delete-orphan", order_by="CartItem.dish_id", lazy="selectin"
    )


class CartItem(Base):
    __tablename__ = "cart_items"
    __table_args__ = (CheckConstraint("quantity > 0", name="positive_quantity"),)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("carts.user_id", ondelete="CASCADE"), primary_key=True
    )
    dish_id: Mapped[str] = mapped_column(ForeignKey("dishes.id"), primary_key=True)
    quantity: Mapped[int]
    dish: Mapped[Dish] = relationship(lazy="joined")


class OrderConfirmation(Base):
    __tablename__ = "order_confirmations"

    token_hash: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    snapshot: Mapped[dict] = mapped_column(JSONB)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    second_stage: Mapped[bool]


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    confirmation_hash: Mapped[str] = mapped_column(
        ForeignKey("order_confirmations.token_hash"), unique=True
    )
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"))
    total: Mapped[int]
    city: Mapped[str]
    address: Mapped[str | None]
    eta_minutes: Mapped[int]
    placed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str]
    items: Mapped[list[OrderItem]] = relationship()


class OrderItem(Base):
    __tablename__ = "order_items"

    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), primary_key=True)
    dish_id: Mapped[str] = mapped_column(ForeignKey("dishes.id"), primary_key=True)
    name: Mapped[str]
    price: Mapped[int]
    quantity: Mapped[int]


class Group(Base):
    __tablename__ = "order_groups"

    id: Mapped[str] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"))
    invite_hash: Mapped[str] = mapped_column(unique=True)
    title: Mapped[str]
    budget: Mapped[int]
    version: Mapped[int] = mapped_column(default=0)
    status: Mapped[str] = mapped_column(default="OPEN")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    members: Mapped[list[GroupMember]] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )
    items: Mapped[list[GroupItem]] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )


class GroupMember(Base):
    __tablename__ = "group_members"

    group_id: Mapped[str] = mapped_column(
        ForeignKey("order_groups.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    name: Mapped[str]
    rules: Mapped[dict] = mapped_column(JSONB)


class GroupItem(Base):
    __tablename__ = "group_items"
    __table_args__ = (CheckConstraint("quantity BETWEEN 1 AND 99", name="group_quantity"),)

    group_id: Mapped[str] = mapped_column(
        ForeignKey("order_groups.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    dish_id: Mapped[str] = mapped_column(ForeignKey("dishes.id"), primary_key=True)
    quantity: Mapped[int]
    dish: Mapped[Dish] = relationship(lazy="joined")
