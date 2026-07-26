import os


# TODO [SECURITY]: Never use a hardcoded fallback for SECRET_KEY in production.
# Why: SECRET_KEY is used by Flask to sign session cookies and tokens.
# If someone reads your source code, they can forge sessions.
# Better approach: raise an error if SECRET_KEY is missing in production:
#
# SECRET_KEY = os.environ.get("SECRET_KEY")
# if not SECRET_KEY and os.environ.get("FLASK_ENV") != "development":
#     raise RuntimeError("SECRET_KEY environment variable is required in production")

# TODO [IMPROVEMENT]: Split config into multiple classes + use config_map for environment selection.
# Why: Different environments need different settings (e.g., DEBUG=True in dev, False in prod).
# Flask's standard pattern:
#
# class DevelopmentConfig(Config):
#     DEBUG = True
#     SQLALCHEMY_DATABASE_URI = "sqlite:///mono_varta_dev.db"
#
# class ProductionConfig(Config):
#     DEBUG = False
#     SQLALCHEMY_DATABASE_URI = os.environ["DATABASE_URL"]  # fail loud if missing
#
# class TestingConfig(Config):
#     TESTING = True
#     SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
#     MONOBANK_RATE_LIMIT_SECONDS = 0  # no waiting in tests!
#
# # This dictionary lets you select config by name (string → class)
# config_map = {
#     "development": DevelopmentConfig,
#     "production": ProductionConfig,
#     "testing": TestingConfig,
# }
#
# ─── How to use config_map in the app factory (src/__init__.py): ───
#
# from src.config import config_map
#
# def create_app(config_name: str = None):
#     """Application factory. Pass config_name or read from FLASK_ENV."""
#     app = Flask(__name__)
#
#     # Determine which config to use:
#     # 1. Explicitly passed argument (useful in tests: create_app("testing"))
#     # 2. FLASK_ENV environment variable
#     # 3. Default to "development"
#     env = config_name or os.environ.get("FLASK_ENV", "development")
#     config_class = config_map.get(env)
#
#     if config_class is None:
#         raise ValueError(f"Unknown config environment: '{env}'. "
#                          f"Available: {list(config_map.keys())}")
#
#     app.config.from_object(config_class)
#     ...
#
# ─── Usage examples: ───
#
# # In production (env var):
# # FLASK_ENV=production flask run
#
# # In tests:
# # app = create_app("testing")
#
# # From CLI:
# # uv run flask --app "src:create_app" run    → defaults to "development"


class Config:
    """Base configuration."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "change-me-in-production")

    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///mono_varta.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # ─── Celery Configuration ───
    # Celery needs a "broker" (message queue) to send tasks to workers.
    # Redis is the most popular choice — it's fast, simple, and works as both broker AND result backend.
    #
    # broker_url: where Celery sends tasks (Redis database 0)
    # result_backend: where Celery stores task results (Redis database 0)
    CELERY_BROKER_URL = os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0")
    CELERY_RESULT_BACKEND = os.environ.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/0")

    # TODO [CELERY]: Consider using a separate Redis database for results (e.g., redis://localhost:6379/1)
    # to isolate task results from broker messages. This makes it easier to flush results
    # without affecting pending tasks.

    # ─── Monobank API Configuration ───
    # Moved here from services/monobank.py so they can be overridden per environment.
    # Why: In tests, you want RATE_LIMIT=0 (no waiting) and BASE_URL pointing to a mock server.
    # In production, you might want a longer TIMEOUT for reliability.
    MONOBANK_BASE_URL = os.environ.get("MONOBANK_BASE_URL", "https://api.monobank.ua")
    MONOBANK_RATE_LIMIT_SECONDS = int(os.environ.get("MONOBANK_RATE_LIMIT", "60"))
    MONOBANK_REQUEST_TIMEOUT = int(os.environ.get("MONOBANK_TIMEOUT", "30"))


class TestingConfig(Config):
    """Configuration for running tests.

    Key differences from base Config:
    - TESTING=True enables Flask test mode (better error propagation)
    - In-memory SQLite for fast, isolated tests (no leftover data between runs)
    - Monobank rate limit disabled (no sleep() in tests)
    - Celery tasks execute synchronously (no need for Redis/worker during tests)
    """

    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"

    # Disable rate limiting so tests run instantly
    MONOBANK_RATE_LIMIT_SECONDS = 0
    MONOBANK_REQUEST_TIMEOUT = 5
    MONOBANK_BASE_URL = "http://mock-monobank"

    # Celery: execute tasks eagerly (synchronously) during tests
    CELERY_TASK_ALWAYS_EAGER = True
    CELERY_TASK_EAGER_PROPAGATES = True

    # !TODO [SECURITY]: Add encryption key for sensitive data (e.g., monobank tokens).
    # This key will be used by Fernet to encrypt/decrypt tokens before storing in DB.
    # Generate once with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    # Store in environment variable, NEVER in source code.
    # ENCRYPTION_KEY = os.environ.get("ENCRYPTION_KEY")
