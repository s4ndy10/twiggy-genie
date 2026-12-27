"""Delete persisted chat state when its authentication session is revoked."""

from alembic import op

revision = "d931ec73fb12"
down_revision = "c821db62ea01"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        "DELETE FROM chat_states WHERE token_hash NOT IN "
        "(SELECT token_hash FROM sessions)"
    )
    op.create_foreign_key(
        "chat_states_session_fk", "chat_states", "sessions",
        ["token_hash"], ["token_hash"], ondelete="CASCADE",
    )


def downgrade():
    op.drop_constraint("chat_states_session_fk", "chat_states", type_="foreignkey")
