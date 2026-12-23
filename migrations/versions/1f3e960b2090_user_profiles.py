"""Store user preferences and delivery location"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "1f3e960b2090"
down_revision = "7868b2299720"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("city", sa.String(), nullable=True))
    op.add_column("users", sa.Column("address", sa.String(), nullable=True))
    op.add_column("users", sa.Column("lat", sa.Double(), nullable=True))
    op.add_column("users", sa.Column("lng", sa.Double(), nullable=True))
    op.add_column("users", sa.Column("diet", sa.String(), nullable=True))
    op.add_column(
        "users",
        sa.Column(
            "allergens",
            postgresql.ARRAY(sa.String()),
            server_default="{}",
            nullable=False,
        ),
    )
    op.add_column(
        "users", sa.Column("budget", sa.Integer(), server_default="500", nullable=False)
    )


def downgrade() -> None:
    op.drop_column("users", "budget")
    op.drop_column("users", "allergens")
    op.drop_column("users", "diet")
    op.drop_column("users", "lng")
    op.drop_column("users", "lat")
    op.drop_column("users", "address")
    op.drop_column("users", "city")
