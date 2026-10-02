"""Shared pytest fixtures for the Mono Varta test suite.

Fixtures defined here are automatically available to all test files.
Each test gets a fresh database (in-memory SQLite) with all tables created.
"""

import pytest

from src import create_app
from src.config import TestingConfig
from src.database import db as _db
import fakeredis
from src.services.auth_service import AuthService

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
    db.session.expire_on_commit = False
    from tests.factories import AccountFactory, JarFactory, TransactionFactory, UserFactory

    # Bind each factory to the current test session
    for factory_cls in [UserFactory, AccountFactory, JarFactory, TransactionFactory]:
        factory_cls._meta.sqlalchemy_session = db.session

    return db.session


@pytest.fixture(autouse=True)
def mock_redis(app):
    """Overrides real Redis with an in-memory fake for all tests."""
    # Створюємо фейковий клієнт
    fake_redis_client = fakeredis.FakeRedis(decode_responses=True)

    # Підміняємо реальний redis у нашому тестовому Flask-додатку
    app.redis = fake_redis_client

    # Повертаємо клієнт (на випадок, якщо якийсь тест захоче перевірити його стан напряму)
    yield fake_redis_client

    # Очищаємо фейкову базу після тесту
    fake_redis_client.flushall()


@pytest.fixture(scope="function")
def auth_headers(app):
    """Generate headers with a valid JWT access token for a given user.

    Usage in test:
        def test_something(client, auth_headers, session):
            user = UserFactory()
            headers = auth_headers(user.id)
            response = client.get(f"/api/users/{user.id}", headers=headers)
    """

    def _create_headers(user_id: int) -> dict:
        auth_service = AuthService(app.redis)
        tokens = auth_service.create_token_pair(user_id)
        return {"Authorization": f"Bearer {tokens['access_token']}"}

    return _create_headers

# ─── AUTH FIXTURES ────────────────────────────────────────────────────────────
# TODO [AUTH]: Uncomment these after implementing AuthService and jwt_required.
# Install: uv add --extra test fakeredis
#
# @pytest.fixture(scope="function")
# def mock_redis(app):
#     """Replace app.redis with a fake in-memory Redis for tests.
#
#     Why: Tests shouldn't depend on a running Redis server.
#     fakeredis behaves identically to real Redis but runs in-memory.
#
#     Install: uv add --extra test fakeredis
#     """
#     import fakeredis
#     fake = fakeredis.FakeRedis(decode_responses=True)
#     app.redis = fake
#     yield fake
#     fake.flushall()
#
#
# @pytest.fixture(scope="function")
# def auth_headers(app, session, mock_redis):
#     """Helper that creates a user and returns auth headers for requests.
#
#     Usage:
#         def test_something(client, auth_headers):
#             user, headers = auth_headers()
#             response = client.get(f"/api/users/{user.id}", headers=headers)
#
#     Returns a factory function so you can create multiple authenticated users.
#     """
#     from tests.factories import UserFactory
#     from src.services.auth_service import AuthService
#
#     def _make(user=None):
#         if user is None:
#             user = UserFactory()
#             user.set_password("testpassword123")
#             session.commit()
#         auth_service = AuthService(redis_client=app.redis)
#         tokens = auth_service.create_token_pair(user.id)
#         headers = {"Authorization": f"Bearer {tokens['access_token']}"}
#         return user, headers
#
#     return _make
