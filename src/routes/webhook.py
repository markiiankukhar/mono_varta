"""Webhook routes for receiving real-time Monobank transaction updates."""

from http import HTTPStatus
from flask import Blueprint, request, current_app

from src.database import db
from src.models import Account, User
from src.utils.responses import error_response, success_response, handle_errors
from src.tasks.sync import process_webhook_transaction

webhooks_bp = Blueprint("webhooks", __name__, url_prefix="/api/webhooks")


@webhooks_bp.route("/monobank-transactions", methods=["POST"])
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
                "id": "ZuHWzqkKGVo=",       # Unique transaction ID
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
    
    TODO [webhook]: Implement this endpoint
    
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
