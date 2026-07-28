from flask import Flask


def register_routes(app: Flask) -> None:
    """Register all application blueprints."""
    # TODO [IMPROVEMENT]: As the app grows, consider using a loop to auto-register blueprints.
    # Why: With many route files (users, accounts, transactions, webhooks, auth...),
    # remembering to import and register each one manually is error-prone.
    #
    # Example with explicit list:
    #
    # from src.routes.user import users_bp
    # from src.routes.transaction import transactions_bp
    # from src.routes.webhook import webhooks_bp
    #
    # blueprints = [users_bp, transactions_bp, webhooks_bp]
    # for bp in blueprints:
    #     app.register_blueprint(bp)

    from src.routes.user import users_bp
    from src.routes.account import account_bp
    from src.routes.jars import jars_bp
    from src.routes.transaction import transactions_bp
    app.register_blueprint(transactions_bp)
    app.register_blueprint(users_bp)
    app.register_blueprint(account_bp)
    app.register_blueprint(jars_bp)