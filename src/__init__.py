from flask import Flask
from flask_migrate import Migrate

from src.config import Config
from src.database import db

migrate = Migrate()


def create_app(config_class=Config):
    """Application factory for the Mono Varta Flask app."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)

    # Import models so Alembic can detect them
    import src.models  # noqa: F401

    # Register blueprints
    from src.routes import register_routes

    register_routes(app)

    return app
