from flask import Flask
from flask_migrate import Migrate

from src.config import Config
from src.database import db
from src.services.monobank import MonobankService

migrate = Migrate()


def create_app(config_class=Config):
    """Application factory for the Mono Varta Flask app."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)

    # Initialize MonobankService with settings from config.
    # Why register it on app? So routes can access it via current_app.monobank.
    # Why pass config values here? So tests can override them (e.g., rate_limit=0).
    app.monobank = MonobankService(
        base_url=app.config["MONOBANK_BASE_URL"],
        timeout=app.config["MONOBANK_REQUEST_TIMEOUT"],
        rate_limit=app.config["MONOBANK_RATE_LIMIT_SECONDS"],
    )

    # Import models so Alembic can detect them
    import src.models  # noqa: F401

    # Register blueprints
    from src.routes import register_routes

    register_routes(app)

    # TODO [IMPROVEMENT]: Register global error handlers for consistent API responses.
    # Why: Without error handlers, Flask returns HTML error pages by default (e.g., 404, 500).
    # For a JSON API, you want every error to return a JSON response with a proper status code.
    # This prevents unexpected HTML responses from reaching your frontend/clients.
    # Example:
    #
    # from src.utils.responses import error_response
    # from http import HTTPStatus
    #
    # @app.errorhandler(404)
    # def not_found(error):
    #     return error_response("Resource not found", code="NOT_FOUND", status_code=HTTPStatus.NOT_FOUND)
    #
    # @app.errorhandler(500)
    # def internal_error(error):
    #     db.session.rollback()
    #     return error_response("Internal server error", code="INTERNAL", status_code=HTTPStatus.INTERNAL_SERVER_ERROR)

    # TODO [IMPROVEMENT]: Configure logging for production.
    # Why: print() statements disappear in production and don't include timestamps or levels.
    # Example:
    #
    # import logging
    # if not app.debug:
    #     handler = logging.StreamHandler()
    #     handler.setLevel(logging.INFO)
    #     formatter = logging.Formatter('[%(asctime)s] %(levelname)s in %(module)s: %(message)s')
    #     handler.setFormatter(formatter)
    #     app.logger.addHandler(handler)
    #     app.logger.setLevel(logging.INFO)

    # TODO [IMPROVEMENT]: Add a health check endpoint.
    # @app.route("/health")
    # def health():
    #     return {"status": "ok"}, 200

    return app
