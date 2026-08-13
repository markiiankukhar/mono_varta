"""Webhook routes for receiving real-time Monobank transaction updates."""

from http import HTTPStatus

from flask import Blueprint, current_app, request

from src.database import db
from src.models import Account, User
from src.tasks.sync import process_webhook_transaction
from src.utils.responses import error_response, handle_errors, success_response

webhooks_bp = Blueprint("webhooks", __name__, url_prefix="/api/webhooks")


@webhooks_bp.route("/monobank-transactions", methods=["POST", "GET"])
@handle_errors
def receive_transaction():
    """
    Receive new transactions from Monobank webhook.

    Monobank sends a POST with transaction data signed via X-Sign header.
    We verify the signature, then queue async processing via Celery.

    GET returns a simple health check (useful for verifying the URL is reachable).
    """
    if request.method == "GET":
        return success_response(
            message="Webhook endpoint is active",
            status_code=HTTPStatus.OK,
        )

    raw_body = request.get_data()
    x_sign = request.headers.get("X-Sign")

    data = request.get_json(silent=True) or {}
    webhook_data = data.get("data", {})
    account_id = webhook_data.get("account")
    statement_item = webhook_data.get("statementItem")

    if not account_id or not statement_item:
        return error_response(
            message="Invalid webhook payload",
            status_code=HTTPStatus.BAD_REQUEST,
        )

    account = Account.query.filter_by(account_id=account_id).first()
    if not account:
        current_app.logger.warning("Webhook received for non-existent account: %s", account_id)
        return error_response(
            message="Account not found",
            status_code=HTTPStatus.NOT_FOUND,
        )

    user = db.session.get(User, account.user_id)
    if not user or not user.monobank_token:
        return error_response(
            message="User monobank token missing",
            status_code=HTTPStatus.UNAUTHORIZED,
        )

    # Verify webhook signature
    if not x_sign or not current_app.monobank.verify_signature(raw_body, x_sign, user.monobank_token):
        current_app.logger.warning("Invalid webhook signature for user %s", user.id)
        return error_response(
            message="Invalid webhook signature",
            status_code=HTTPStatus.FORBIDDEN,
        )

    # Queue async processing
    process_webhook_transaction.delay(account_id, statement_item)

    return success_response(
        data={"status": "processing"},
        message="Webhook received",
        status_code=HTTPStatus.OK,
    )
