import os


class Config:
    """Base configuration shared across all environments."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "change-me-in-production")

    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///mono_varta.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # JWT
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "jwt-change-me-in-production")
    JWT_ALGORITHM = "HS256"
    JWT_ACCESS_TOKEN_EXPIRES = int(os.environ.get("JWT_ACCESS_TOKEN_EXPIRES", 60 * 60 * 24 * 7))  # 7 days
    JWT_REFRESH_TOKEN_EXPIRES = int(os.environ.get("JWT_REFRESH_TOKEN_EXPIRES", 60 * 60 * 24 * 30))  # 30 days

    # Redis (auth token storage/revocation, separate from Celery broker)
    REDIS_URL = os.environ.get("REDIS_URL", "redis://redis:6379/1")

    # Celery
    CELERY_BROKER_URL = os.environ.get("CELERY_BROKER_URL", "redis://redis:6379/0")
    CELERY_RESULT_BACKEND = os.environ.get("CELERY_RESULT_BACKEND", "redis://redis:6379/2")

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

    # MinIO (S3-compatible storage for report PDFs)
    MINIO_ENDPOINT = os.environ.get("MINIO_ENDPOINT", "minio:9000")
    MINIO_ACCESS_KEY = os.environ.get("MINIO_ACCESS_KEY", "minioadmin")
    MINIO_SECRET_KEY = os.environ.get("MINIO_SECRET_KEY", "minioadmin")
    MINIO_SECURE = os.environ.get("MINIO_SECURE", "false").lower() == "true"
    MINIO_BUCKET = os.environ.get("MINIO_BUCKET", "reports")

    # Email (SMTP for report delivery)
    MAIL_SERVER = os.environ.get("MAIL_SERVER", "smtp.gmail.com")
    MAIL_PORT = int(os.environ.get("MAIL_PORT", "587"))
    MAIL_USE_TLS = os.environ.get("MAIL_USE_TLS", "true").lower() == "true"
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "")
    MAIL_DEFAULT_SENDER = os.environ.get("MAIL_DEFAULT_SENDER", "noreply@mono-varta.local")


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
        if not os.environ.get("JWT_SECRET_KEY"):
            raise RuntimeError("JWT_SECRET_KEY environment variable is required in production")


class TestingConfig(Config):
    """In-memory database, no rate limits, eager Celery."""

    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"

    JWT_ACCESS_TOKEN_EXPIRES = 60 * 60  # 1 hour
    JWT_REFRESH_TOKEN_EXPIRES = 60 * 60 * 24  # 1 day
    JWT_SECRET_KEY = "test-jwt-secret-not-for-production"
    REDIS_URL = "redis://localhost:6379/15"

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
