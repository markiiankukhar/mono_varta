import logging
from http import HTTPStatus

from flask import Flask, jsonify
from flask_migrate import Migrate

from src.celery_app import make_celery
from src.config import Config
from src.database import db
from src.services.monobank_service import MonobankService

from flask_bcrypt import Bcrypt

migrate = Migrate()
bcrypt = Bcrypt()
# Celery instance — initialized in create_app(), but declared here
# so other modules can import it: `from src import celery`
celery = None


def create_app(config_class=Config):
    """Application factory for the Mono Varta Flask app."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    bcrypt.init_app(app)

    # Initialize Celery
    global celery
    celery = make_celery(app)

    # Initialize MonobankService
    app.monobank = MonobankService(
        base_url=app.config["MONOBANK_BASE_URL"],
        timeout=app.config["MONOBANK_REQUEST_TIMEOUT"],
        rate_limit=app.config["MONOBANK_RATE_LIMIT_SECONDS"],
    )

    # ─── Initialize Redis (for JWT refresh token storage) ────────────────────
    # [AUTH]: Uncomment after installing redis: uv add redis
    # Pattern is the same as MonobankService — store on app for access via current_app.redis
    #
    import redis
    app.redis = redis.Redis.from_url(
        app.config["REDIS_URL"],
        decode_responses=True,  # Return str instead of bytes
    )

    # For tests: use fakeredis (uv add --extra test fakeredis)
    # In conftest.py, override app.redis with fakeredis.FakeRedis()

    # Import models so Alembic can detect them
    import src.models  # noqa: F401

    # Register blueprints
    from src.routes import register_routes

    register_routes(app)

    # Register CLI commands
    from src.cli.seed_mcc import seed_mcc_command

    app.cli.add_command(seed_mcc_command)

    # Register global error handlers
    _register_error_handlers(app)

    # Configure logging for production
    if not app.debug and not app.testing:
        _configure_logging(app)

    # Health check endpoint
    @app.route("/health")
    def health():
        return jsonify({"status": "ok"}), 200

    return app


def _register_error_handlers(app: Flask) -> None:
    """Register JSON error handlers for common HTTP errors."""

    @app.errorhandler(404)
    def not_found(error):
        return jsonify({"error": {"code": "NOT_FOUND", "message": "Resource not found"}}), HTTPStatus.NOT_FOUND

    @app.errorhandler(405)
    def method_not_allowed(error):
        return jsonify(
            {"error": {"code": "METHOD_NOT_ALLOWED", "message": "Method not allowed"}}
        ), HTTPStatus.METHOD_NOT_ALLOWED

    @app.errorhandler(422)
    def unprocessable(error):
        return jsonify(
            {"error": {"code": "UNPROCESSABLE_ENTITY", "message": "Unprocessable entity"}}
        ), HTTPStatus.UNPROCESSABLE_ENTITY

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        return jsonify(
            {"error": {"code": "INTERNAL_ERROR", "message": "Internal server error"}}
        ), HTTPStatus.INTERNAL_SERVER_ERROR


def _configure_logging(app: Flask) -> None:
    """Set up structured logging for production."""
    handler = logging.StreamHandler()
    handler.setLevel(logging.INFO)
    formatter = logging.Formatter("[%(asctime)s] %(levelname)s in %(module)s: %(message)s")
    handler.setFormatter(formatter)
    app.logger.addHandler(handler)
    app.logger.setLevel(logging.INFO)


# Auto-create app for Celery workers (`celery -A src:celery worker`)
if celery is None:
    create_app()
