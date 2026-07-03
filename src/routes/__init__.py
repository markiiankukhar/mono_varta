from flask import Flask


def register_routes(app: Flask) -> None:
    """Register all application blueprints."""
    from src.routes.users import users_bp

    app.register_blueprint(users_bp)
