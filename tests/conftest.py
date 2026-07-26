"""Shared pytest fixtures for the Mono Varta test suite.

Fixtures defined here are automatically available to all test files.
Each test gets a fresh database (in-memory SQLite) with all tables created.
"""

import pytest

from src import create_app
from src.config import TestingConfig
from src.database import db as _db


@pytest.fixture(scope="session")
def app():
    """Create the Flask application once per test session.

    Uses TestingConfig which provides:
    - In-memory SQLite (fast, no cleanup needed)
    - TESTING=True (better error propagation)
    - Disabled Monobank rate limits
    """
    app = create_app(config_class=TestingConfig)

    # Establish application context for the entire test session
    with app.app_context():
        yield app


@pytest.fixture(scope="function")
def db(app):
    """Provide a clean database for each test.

    Creates all tables before the test and drops them after.
    This guarantees complete isolation between tests — no leftover data.
    """
    _db.create_all()

    yield _db

    _db.session.rollback()
    _db.drop_all()


@pytest.fixture(scope="function")
def client(app, db):
    """Flask test client for making HTTP requests.

    Depends on `db` fixture to ensure tables exist before any request.

    Usage in tests:
        def test_get_user(client):
            response = client.get("/api/users/1")
            assert response.status_code == 200
    """
    return app.test_client()


@pytest.fixture(scope="function")
def session(db):
    """Direct access to the SQLAlchemy session for test setup.

    Use this to insert test data directly without going through HTTP endpoints.
    Also configures Factory Boy to use this session for model creation.

    Usage:
        def test_something(session):
            user = UserFactory()  # auto-committed to this session
    """
    from tests.factories import UserFactory, AccountFactory, JarFactory, TransactionFactory

    # Bind each factory to the current test session
    for factory_cls in [UserFactory, AccountFactory, JarFactory, TransactionFactory]:
        factory_cls._meta.sqlalchemy_session = db.session

    return db.session
