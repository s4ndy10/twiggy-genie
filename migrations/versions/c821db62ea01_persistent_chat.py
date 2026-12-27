"""Persist Genie conversations across workers and cold starts."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "c821db62ea01"
down_revision = "b9ce4d0d3942"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "chat_states",
        sa.Column("token_hash", sa.String(), primary_key=True),
        sa.Column("state", postgresql.JSONB(), nullable=False),
    )


def downgrade():
    op.drop_table("chat_states")
