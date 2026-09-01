"""Webhook routes for receiving real-time Monobank transaction updates."""

from http import HTTPStatus

from flask import Blueprint, current_app, request

from src.models import Account, User
from src.tasks.sync import process_webhook_transaction
from src.utils.responses import error_response, handle_errors, success_response

webhooks_bp = Blueprint("webhooks", __name__, url_prefix="/api/webhooks")


@webhooks_bp.route("/monobank-transactions", methods=["POST", "GET"])
@handle_errors
def receive_transaction():
    """
    Receive new transactions from Monobank webhook.

    WHY: Real-time transaction updates instead of polling every 6 hours.
    Monobank sends new transactions immediately when they happen (within seconds).
    This endpoint is the callback URL we registered with Monobank during user creation.

    WEBHOOK FORMAT (from Monobank):
    {
        "type": "StatementItem",
        "data": {
            "account": "xJ7...",            # Account ID (same as in personal/statement)
            "statementItem": {
                "id    # [AUTH]: Register auth blueprint after implementing the routes.
    # from src.routes.auth import auth_bp
    # blueprints.append(auth_bp)": "ZuHWzqkKGVo=",       # Unique transaction ID
                "time": 1554848214,          # Unix timestamp
                "description": "Кафе Мрія",
                "mcc": 5812,
                "amount": -9500,             # Amount in smallest unit (kopiyky for UAH)
                "currencyCode": 980,         # ISO 4217 code
                "balance": 150000,           # Account balance after transaction
                "hold": false,
                "cashbackAmount": 95
            }
        }
    }

    SECURITY: Monobank signs the request with X-Sign header using HMAC-SHA256(body, token).
    We MUST verify this signature to prevent:
    - Replay attacks (attacker reuses old webhook)
    - Spoofing (attacker creates fake transactions)
    - Man-in-the-middle attacks

     [webhook]: Implement this endpoint
    
    Steps:
    1. Get raw request body (as bytes) and X-Sign header
    2. Get account by account_id from request, then get user
    # 3. Verify webhook signature: call current_app.monobank.verify_signature(body, x_sign, user.monobank_token)
    # 4. If signature invalid: return 403 Forbidden, log security warning (potential attack)
    5. Parse transaction data: extract accountId and statementItem from body
    6. Queue asynchronous processing: call store_monobank_transaction.delay(account_id, tx_data)
    7. Return 200 OK immediately (non-blocking, Monobank doesn't need response body)

    Docs: https://api.monobank.ua/docs/index.html#tag/Vebhuki/paths/~1webhook/post
    """
    if request.method == "GET":
        return success_response(
            message="Webhook endpoint is active",
            status_code=HTTPStatus.OK,
        )
    # 1. Get raw request body (as bytes) and X-Sign header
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

    # 2. Get account by account_id from request, then get user
    account = Account.query.filter_by(account_id=account_id).first()
    if not account:
        current_app.logger.warning(f"Webhook received for non-existent account: {account_id}")
        return error_response(
            message="Account not found",
            status_code=HTTPStatus.NOT_FOUND,
        )

    user = User.query.get(account.user_id)
    # Перевіряємо наявність зв'язаної моделі monobank_connection та самого токена
    if not user or not user.monobank_connection or not user.monobank_connection.token:
        return error_response(
            message="User monobank token missing",
            code="UNAUTHORIZED",
            status_code=HTTPStatus.UNAUTHORIZED,
        )

    # Отримуємо токен через hybrid_property
    mono_token = user.monobank_connection.token

    # 3 & 4. Перевіряємо підпис X-Sign з використанням розшифрованого токена
    if not x_sign or not current_app.monobank.verify_signature(raw_body, x_sign, mono_token):
        current_app.logger.warning(f"Security warning: Invalid webhook signature for user {user.id}")
        return error_response(
            message="Invalid webhook signature",
            code="FORBIDDEN",
            status_code=HTTPStatus.FORBIDDEN,
        )
    # 5 & 6. Queue asynchronous processing (pass account_id and statementItem)
    process_webhook_transaction.delay(account_id, statement_item)

    # 7. Return 200 OK immediately
    return success_response(
        data={"status": "processing"},
        message="Webhook received",
        status_code=HTTPStatus.OK,
    )
