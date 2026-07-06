from flask import Flask


def register_routes(app: Flask) -> None:
    """Register all application blueprints."""
    # Import and register blueprints here as they are added, e.g.:
    from src.routes.user import users_bp

    app.register_blueprint(users_bp)
