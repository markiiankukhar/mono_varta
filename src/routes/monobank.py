"""Monobank routes — connect/disconnect Monobank, manage connection.

Endpoints:
    POST /api/monobank/connect  — link Monobank token, sync accounts/jars
    # DELETE /api/monobank/disconnect  — unlink Monobank (future)
    # GET /api/monobank/status          — check connection status (future)
"""

from flask import Blueprint

from src.middlewares import jwt_required
from src.utils.responses import handle_errors

monobank_bp = Blueprint("monobank", __name__, url_prefix="/api/monobank")


@monobank_bp.route("/connect", methods=["POST"])
@jwt_required
@handle_errors
def connect():
    """Connect the authenticated user's Monobank account.

    Validates the Monobank personal token, creates a MonobankConnection,
    syncs accounts/jars, triggers background transaction sync, and sets up webhook.

    Request body:
        {
            "token": "monobank_personal_api_token"
        }

    Success response (201):
        {
            "data": {
                "monobank_connection_id": 1,
                "accounts_synced": 3,
                "jars_synced": 2
            },
            "message": "Monobank connected successfully. Transactions are being synced in the background."
        }

    Error responses:
        - No JSON body → 400, INVALID_BODY
        - Missing token → 400, VALIDATION_ERROR
        - Already connected → 409, CONFLICT
        - Invalid Monobank token (403 from API) → 400, INVALID_TOKEN
        - Monobank API error → 502, EXTERNAL_SERVICE_ERROR

    Steps to implement:
        1. Get the authenticated user from g.current_user (set by @jwt_required)
        2. Parse JSON body, extract "token" field
        3. Validate token is present (return 400 if missing)
        4. Check user.monobank_connection is None (return 409 if already linked)
        5. Call current_app.monobank.get_client_info(token) to validate the token
           - Catch MonobankAPIError:
             - If status 403 → return 400, INVALID_TOKEN
             - Otherwise → return 502, EXTERNAL_SERVICE_ERROR
        6. Extract client_id from response: client_data.get("clientId")
        7. Optionally fill user.first_name / user.last_name from client_data["name"]
           (only if user hasn't set them yet)
        8. Create MonobankConnection(user_id=user.id, token=token, client_id=client_id)
        9. Iterate client_data["accounts"] → create Account for each:
           - account_id, user_id, currency_code, balance, credit_limit, type, iban
        10. Iterate client_data["jars"] → create Jar for each:
            - jar_id, user_id, title, description, currency_code, balance, goal
        11. db.session.commit()
        12. Trigger background sync: for each account, call sync_transactions.delay(account.id)
        13. Setup webhook:
            - callback_url = get_callback_url(current_app)
            - current_app.monobank.setup_webhook(token, callback_url)
            - mono_conn.webhook_verified = True
            - db.session.commit()
            - Wrap in try/except — webhook failure is non-fatal (log and continue)
        14. Return 201 with monobank_connection_id, accounts_synced, jars_synced

    Imports needed:
        from flask import g
        from src.models import Account, Jar, User
        from src.models.monobank_connection import MonobankConnection
        from src.services.monobank_service import MonobankAPIError
        from src.tasks.sync import sync_transactions
        from src.utils.webhook import get_callback_url
    """
    # YOUR CODE HERE
    raise NotImplementedError
