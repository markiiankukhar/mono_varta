from flask import Flask

from src.routes.account import account_bp
from src.routes.jars import jars_bp
from src.routes.monobank import monobank_bp
from src.routes.transaction import transactions_bp
from src.routes.user import users_bp
from src.routes.webhook import webhooks_bp


def register_routes(app: Flask) -> None:
    """Register all application blueprints."""
    blueprints = [users_bp, account_bp, jars_bp, transactions_bp, webhooks_bp, monobank_bp]

    # TODO [AUTH]: Register auth blueprint after implementing the routes.
    # from src.routes.auth import auth_bp
    # blueprints.append(auth_bp)

    for bp in blueprints:
        app.register_blueprint(bp)
