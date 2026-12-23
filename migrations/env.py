from alembic import context

from twiggy.db import get_engine
from twiggy.models import Base


with get_engine().connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
