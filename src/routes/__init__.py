from flask import Flask
from src.routes.account import account_bp
from src.routes.jars import jars_bp
from src.routes.transaction import transactions_bp
from src.routes.user import users_bp


def register_routes(app: Flask) -> None:
    """Register all application blueprints."""
    blueprints = [users_bp, account_bp, jars_bp, transactions_bp]

    for bp in blueprints:
        app.register_blueprint(bp)
