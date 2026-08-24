import os


class Config:
    """Base configuration shared across all environments."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "change-me-in-production")

    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///mono_varta.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Celery
    CELERY_BROKER_URL = os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0")
    CELERY_RESULT_BACKEND = os.environ.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/1")

    # Monobank API
    MONOBANK_BASE_URL = os.environ.get("MONOBANK_BASE_URL", "https://api.monobank.ua")
    MONOBANK_RATE_LIMIT_SECONDS = int(os.environ.get("MONOBANK_RATE_LIMIT", "60"))
    MONOBANK_REQUEST_TIMEOUT = int(os.environ.get("MONOBANK_TIMEOUT", "30"))

    # Webhook Configuration
    # WEBHOOK_HOST: Base URL where Monobank can reach your callback endpoint
    #   - Must be HTTPS in production (Monobank requirement)
    #   - HTTP allowed for localhost/testing
    #   - Examples: https://abc123.ngrok.io, https://api.example.com, http://localhost:5000
    WEBHOOK_HOST = os.environ.get("WEBHOOK_HOST", "http://localhost:5000")

    # Webhook callback endpoint path (fixed, no need to configure)
    WEBHOOK_ENDPOINT = "/api/webhooks/transactions"

    # Full callback URL is: WEBHOOK_HOST + WEBHOOK_ENDPOINT
    # Example: http://localhost:5000/api/webhooks/transactions


    ENCRYPTION_KEY = os.environ.get("ENCRYPTION_KEY")

class DevelopmentConfig(Config):
    """Local development settings."""

    DEBUG = True


class ProductionConfig(Config):
    """Production settings with strict validation."""

    DEBUG = False

    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 300,
        "pool_size": 5,
        "max_overflow": 10,
    }

    def __init__(self):
        super().__init__()
        if not os.environ.get("SECRET_KEY"):
            raise RuntimeError("SECRET_KEY environment variable is required in production")
        if not os.environ.get("DATABASE_URL"):
            raise RuntimeError("DATABASE_URL environment variable is required in production")


class TestingConfig(Config):
    """In-memory database, no rate limits, eager Celery."""

    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"

    MONOBANK_RATE_LIMIT_SECONDS = 0
    MONOBANK_REQUEST_TIMEOUT = 5
    MONOBANK_BASE_URL = "http://mock-monobank"

    CELERY_TASK_ALWAYS_EAGER = True
    CELERY_TASK_EAGER_PROPAGATES = True

    # Static Fernet key for deterministic test encryption (NOT for production use)
    ENCRYPTION_KEY = "uswtKi2GWE8IdwdAU_cp4qLNCPvMlU3o714WrU075p8="


config_map = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}
