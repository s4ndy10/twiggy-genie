"""Shared group baskets and dietary rules retained through host checkout."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "e042fd84ac23"
down_revision = "d931ec73fb12"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("carts", sa.Column("group_rules", JSONB(), nullable=True))
    op.create_table(
        "order_groups",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("owner_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("restaurant_id", sa.String(), sa.ForeignKey("restaurants.id"), nullable=False),
        sa.Column("invite_hash", sa.String(), nullable=False, unique=True),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("budget", sa.Integer(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "group_members",
        sa.Column("group_id", sa.String(), sa.ForeignKey("order_groups.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("rules", JSONB(), nullable=False),
    )
    op.create_table(
        "group_items",
        sa.Column("group_id", sa.String(), sa.ForeignKey("order_groups.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("dish_id", sa.String(), sa.ForeignKey("dishes.id"), primary_key=True),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.CheckConstraint("quantity BETWEEN 1 AND 99", name="group_quantity"),
    )


def downgrade():
    op.drop_table("group_items")
    op.drop_table("group_members")
    op.drop_table("order_groups")
    op.drop_column("carts", "group_rules")
