import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from main import create_app
from twiggy.db import get_engine, get_session


@pytest.fixture
def connection():
    with get_engine().connect() as conn:
        transaction = conn.begin()
        try:
            yield conn
        finally:
            transaction.rollback()


@pytest.fixture
def client(connection):
    app = create_app()

    def test_session():
        # Endpoint commits release a savepoint, leaving the test transaction intact.
        with Session(connection, join_transaction_mode="create_savepoint") as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    try:
        with TestClient(app) as client:
            yield client
    finally:
        del app.dependency_overrides[get_session]
