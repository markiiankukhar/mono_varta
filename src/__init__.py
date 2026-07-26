from flask import Flask
from flask_migrate import Migrate

from src.config import Config
from src.database import db
from src.services.monobank import MonobankService
from src.celery_app import make_celery

migrate = Migrate()

# Celery instance — initialized in create_app(), but declared here
# so other modules can import it: `from src import celery`
#
# Why not just create it here directly?
# Because Celery needs Flask's config (Redis URL, etc.), which is only available
# after create_app() runs. So we set it to None first, then assign it in create_app().
#
# For Celery workers (`celery -A src:celery worker`), we auto-create the app
# at the bottom of this file so the celery variable is ready at import time.
celery = None


def create_app(config_class=Config):
    """Application factory for the Mono Varta Flask app."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)

    # ─── Initialize Celery ───
    # We create Celery here and store it on the module level so it can be imported
    # by Celery workers: `celery -A src:celery worker`
    # This connects Celery to Flask's config (Redis URL, etc.) and app context.
    global celery
    celery = make_celery(app)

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


# ─── Auto-create app for Celery workers ──────────────────────────────────────
# When Celery starts with: celery -A src:celery worker
# It imports `celery` from this module. At that point, create_app() hasn't been
# called yet, so `celery` would be None.
#
# This block auto-creates the Flask app (and thus the Celery instance) at import time.
# It only runs once — subsequent calls to create_app() will reassign the global.
if celery is None:
    create_app()
