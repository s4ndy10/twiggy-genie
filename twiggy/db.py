import os
from collections.abc import Iterator
from functools import cache

from dotenv import load_dotenv
from sqlalchemy import Engine, create_engine, make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

load_dotenv()


@cache
def get_engine() -> Engine:
    url = os.getenv("DATABASE_URL")
    if not url:
        raise SQLAlchemyError("DATABASE_URL is required")
    # Neon supplies a plain postgresql:// URL. Use Psycopg 3 explicitly.
    database = make_url(url).set(drivername="postgresql+psycopg")
    return create_engine(
        database,
        pool_pre_ping=True,
        pool_size=3,
        max_overflow=2,
        pool_timeout=5,
        connect_args={"connect_timeout": 10},
    )


def get_session() -> Iterator[Session]:
    with Session(get_engine()) as session:
        yield session
