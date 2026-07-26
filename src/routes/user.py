"""User routes — CRUD endpoints for user management."""

from datetime import datetime, timezone
from http import HTTPStatus

from flask import Blueprint, current_app, request

from src.database import db
from src.models import Account, Jar, Transaction, User
from src.services.monobank import MonobankAPIError
from src.utils.responses import error_response, handle_errors, success_response

users_bp = Blueprint("users", __name__, url_prefix="/api/users")


# TODO [IMPROVEMENT]: Extract business logic to src/services/user_service.py
# Routes should only: parse request → validate → call service → return response.


@users_bp.route("", methods=["POST"])
@handle_errors
def create_user():
    """Create a new user by validating their Monobank token."""
    data = request.get_json()
    if not data:
        return error_response("Request body must be JSON", code="INVALID_BODY", status_code=HTTPStatus.BAD_REQUEST)

    email = data.get("email")
    token = data.get("mono_token")

    if not email or not token:
        return error_response(
            "Both 'email' and 'mono_token' are required",
            code="VALIDATION_ERROR",
            status_code=HTTPStatus.BAD_REQUEST,
        )

    # TODO [IMPROVEMENT]: Validate email format + check if user already exists.

    # Monobank errors are only relevant here, so we catch them locally.
    # No need to put this in the generic @handle_errors decorator.
    monobank = current_app.monobank
    try:
        client_data = monobank.get_client_info(token)
    except MonobankAPIError as e:
        # Map Monobank errors to client-facing responses:
        # 403 = invalid token (user's fault → 400)
        # anything else = Monobank is down (not our fault → 502)
        if e.status_code == HTTPStatus.FORBIDDEN:
            return error_response("Invalid Monobank token", code="INVALID_TOKEN", status_code=HTTPStatus.BAD_REQUEST)
        return error_response(e.message, code="EXTERNAL_SERVICE_ERROR", status_code=HTTPStatus.BAD_GATEWAY)

    client_id = client_data.get("clientId")
    mono_name = client_data.get("name", "")

    # TODO [IMPROVEMENT]: Use split(maxsplit=1) for names with patronymics.
    name_parts = mono_name.split(" ")
    first_name = name_parts[0] if len(name_parts) >= 2 else ""
    last_name = name_parts[1] if len(name_parts) >= 2 else ""

    user = User(
        email=email,
        monobank_token=token,
        client_id=client_id,
        first_name=first_name,
        last_name=last_name,
    )
    db.session.add(user)
    db.session.flush()

    # Create jars
    for jar_data in client_data.get("jars", []):
        db.session.add(Jar(
            jar_id=jar_data.get("id"),
            user_id=user.id,
            title=jar_data.get("title"),
            description=jar_data.get("description"),
            currency_code=jar_data.get("currencyCode"),
            balance=jar_data.get("balance", 0),
            goal=jar_data.get("goal", 0),
        ))

    # Create accounts
    for account_data in client_data.get("accounts", []):
        db.session.add(Account(
            account_id=account_data.get("id"),
            user_id=user.id,
            currency_code=account_data.get("currencyCode"),
            balance=account_data.get("balance", 0),
            credit_limit=account_data.get("creditLimit", 0),
            type=account_data.get("type"),
            iban=account_data.get("iban"),
        ))

    # Single commit — atomic: either user + jars + accounts all saved, or nothing.
    db.session.commit()

    # TODO [CELERY]: Replace the synchronous transaction fetch below with a background task.
    # Currently this blocks the HTTP response for minutes (rate-limited API calls with sleep(60)).
    # After implementing src/tasks/sync.py, replace everything below with:
    #
    #   from src.tasks.sync import sync_transactions
    #
    #   # Trigger background fetch for each account (non-blocking, returns immediately)
    #   db_accounts = Account.query.filter_by(user_id=user.id).all()
    #   for db_account in db_accounts:
    #       sync_transactions.delay(account_id=db_account.id)
    #
    #   return success_response(
    #       data={"user_id": user.id, "email": user.email},
    #       message="User created. Transactions are being synced in the background.",
    #       status_code=HTTPStatus.CREATED,
    #   )
    #
    # The user gets an instant response, and transactions appear in DB within minutes.

    # ─── Synchronous fetch (temporary, remove after implementing Celery task) ───
    db_accounts = Account.query.filter_by(user_id=user.id).all()

    for db_account in db_accounts:
        try:
            transactions_data = monobank.get_statements(token, db_account.account_id)
        except MonobankAPIError as e:
            # If statement fetch fails for one account, log and continue with others.
            current_app.logger.warning(f"Failed to fetch statements for account {db_account.account_id}: {e}")
            continue

        # TODO [CELERY]: Move this bulk insert logic into sync_transactions task.
        # Use db.session.bulk_insert_mappings(Transaction, [...]) for better performance
        # when inserting hundreds of transactions at once.
        for tx in transactions_data:
            raw_time = tx.get("time")
            tx_time = datetime.fromtimestamp(raw_time, tz=timezone.utc) if raw_time else None

            db.session.add(Transaction(
                account_id=db_account.id,
                transaction_id=tx.get("id"),
                transaction_time=tx_time,
                description=tx.get("description"),
                amount=tx.get("amount"),
                currency_code=tx.get("currencyCode"),
                balance=tx.get("balance"),
                mcc=tx.get("mcc"),
                original_amount=tx.get("originalAmount"),
                hold=tx.get("hold", False),
                comment=tx.get("comment"),
                receipt_id=tx.get("receiptId"),
                invoice_id=tx.get("invoiceId"),
                counter_edrpou=tx.get("counterEdrpou"),
                counter_iban=tx.get("counterIban"),
                counter_name=tx.get("counterName"),
            ))

    db.session.commit()

    return success_response(
        data={"user_id": user.id, "email": user.email},
        message="User created successfully",
        status_code=HTTPStatus.CREATED,
    )


@users_bp.route("/<int:requested_id>", methods=["GET"])
@handle_errors
def get_user(requested_id: int):
    """Get user profile with accounts and jars."""
    # TODO [IMPROVEMENT]: Use joinedload() for single-query fetch (requires model relationships).
    user = User.query.get_or_404(requested_id, description="User not found")

    user_jars = Jar.query.filter_by(user_id=user.id).all()
    user_accounts = Account.query.filter_by(user_id=user.id).all()

    # TODO [IMPROVEMENT]: Add to_dict() methods to models to avoid this repetition.
    jars_data = [
        {
            "id": jar.id,
            "jar_id": jar.jar_id,
            "title": jar.title,
            "description": jar.description,
            "currency_code": jar.currency_code,
            "balance": jar.balance,
            "goal": jar.goal,
        }
        for jar in user_jars
    ]

    accounts_data = [
        {
            "id": acc.id,
            "account_id": acc.account_id,
            "currency_code": acc.currency_code,
            "balance": acc.balance,
            "credit_limit": acc.credit_limit,
            "type": acc.type,
            "iban": acc.iban,
        }
        for acc in user_accounts
    ]

    return success_response(data={
        "id": user.id,
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "accounts": accounts_data,
        "jars": jars_data,
    })


@users_bp.route("/<int:requested_id>", methods=["PATCH"])
@handle_errors
def update_user(requested_id: int):
    """Partially update user info (first_name, last_name, email)."""
    user = User.query.get_or_404(requested_id, description="User not found")
    data = request.get_json() or {}

    # TODO [SECURITY]: Whitelist fields + validate email uniqueness.
    if "first_name" in data:
        user.first_name = data["first_name"]
    if "last_name" in data:
        user.last_name = data["last_name"]
    if "email" in data:
        user.email = data["email"]

    db.session.commit()

    return success_response(
        data={"id": user.id, "first_name": user.first_name, "last_name": user.last_name, "email": user.email},
        message="User updated successfully",
    )


@users_bp.route("/<int:requested_id>", methods=["DELETE"])
@handle_errors
def delete_user(requested_id: int):
    """Delete user and all related data."""
    user = User.query.get_or_404(requested_id, description="User not found")

    # TODO [IMPROVEMENT]: With cascade relationships this becomes just db.session.delete(user).
    user_accounts = Account.query.filter_by(user_id=user.id).all()
    account_ids = [acc.id for acc in user_accounts]

    if account_ids:
        Transaction.query.filter(Transaction.account_id.in_(account_ids)).delete(synchronize_session=False)

    Account.query.filter_by(user_id=user.id).delete(synchronize_session=False)
    Jar.query.filter_by(user_id=user.id).delete(synchronize_session=False)
    db.session.delete(user)
    db.session.commit()

    return success_response(message=f"User {requested_id} deleted successfully")
