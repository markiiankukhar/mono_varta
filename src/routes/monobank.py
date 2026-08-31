"""Monobank routes — connect/disconnect Monobank, manage connection.

Endpoints:
    POST /api/monobank/connect  — link Monobank token, sync accounts/jars
    # DELETE /api/monobank/disconnect  — unlink Monobank (future)
    # GET /api/monobank/status          — check connection status (future)
"""

from http import HTTPStatus
from flask import Blueprint, g, request, current_app

from src import db
from src.middlewares import jwt_required
from src.models import Account, Jar
from src.models.monobank_connection import MonobankConnection
from src.services.monobank_service import MonobankAPIError
from src.tasks.sync import sync_transactions
from src.utils.responses import handle_errors, error_response, success_response
from src.utils.webhook import get_callback_url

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
    # 1. Get authenticated user from g (set by @jwt_required)
    user = g.current_user

    # 2. Parse JSON body
    data = request.get_json()
    if data is None:
        return error_response(
            "Invalid JSON body",
            code="INVALID_BODY",
            status_code=HTTPStatus.BAD_REQUEST,
        )

    # 3. Validate token present
    token = data.get("token")
    if not token:
        return error_response(
            "Monobank personal token is required",
            code="VALIDATION_ERROR",
            status_code=HTTPStatus.BAD_REQUEST,
        )

    # 4. Check if already connected
    if user.monobank_connection is not None:
        return error_response(
            "Monobank account is already connected",
            code="CONFLICT",
            status_code=HTTPStatus.CONFLICT,
        )

    # 5. Call Monobank API to validate token
    try:
        client_data = current_app.monobank.get_client_info(token)
    except MonobankAPIError as e:
        if e.status_code == HTTPStatus.FORBIDDEN:  # 403
            return error_response(
                "Invalid Monobank personal token",
                code="INVALID_TOKEN",
                status_code=HTTPStatus.BAD_REQUEST,
            )
        return error_response(
            "External Monobank API error",
            code="EXTERNAL_SERVICE_ERROR",
            status_code=HTTPStatus.BAD_GATEWAY,
        )

    # 6. Extract client_id
    client_id = client_data.get("clientId")

    # 7. Fill user name if not set
    full_name = client_data.get("name", "")
    if full_name and not user.first_name and not user.last_name:
        name_parts = full_name.split(" ", 1)
        user.first_name = name_parts[0]
        if len(name_parts) > 1:
            user.last_name = name_parts[1]

    # 8. Create MonobankConnection
    mono_conn = MonobankConnection(
        user_id=user.id,
        token=token,
        client_id=client_id,
    )
    db.session.add(mono_conn)

    # 9. Iterate accounts -> create Account objects
    accounts = []
    for acc_info in client_data.get("accounts", []):
        account = Account(
            account_id=acc_info.get("id"),
            user_id=user.id,
            currency_code=acc_info.get("currencyCode"),
            balance=acc_info.get("balance"),
            credit_limit=acc_info.get("creditLimit"),
            type=acc_info.get("type"),
            iban=acc_info.get("iban"),
        )
        db.session.add(account)
        accounts.append(account)

    # 10. Iterate jars -> create Jar objects
    jars = []
    for jar_info in client_data.get("jars", []):
        jar = Jar(
            jar_id=jar_info.get("id"),
            user_id=user.id,
            title=jar_info.get("title"),
            description=jar_info.get("description"),
            currency_code=jar_info.get("currencyCode"),
            balance=jar_info.get("balance"),
            goal=jar_info.get("goal"),
        )
        db.session.add(jar)
        jars.append(jar)

    # 11. Commit connection, accounts, and jars to DB
    db.session.commit()

    # 12. Trigger background transaction sync
    for account in accounts:
        sync_transactions.delay(account.id)

    # 13. Setup webhook (non-fatal if fails)
    try:
        callback_url = get_callback_url(current_app)
        current_app.monobank.setup_webhook(token, callback_url)
        mono_conn.webhook_verified = True
        db.session.commit()
    except Exception as e:
        current_app.logger.warning(f"Failed to setup Monobank webhook: {e}")

    # 14. Return success response
    return success_response(
        data={
            "monobank_connection_id": mono_conn.id,
            "accounts_synced": len(accounts),
            "jars_synced": len(jars),
        },
        message="Monobank connected successfully. Transactions are being synced in the background.",
        status_code=HTTPStatus.CREATED,
    )
