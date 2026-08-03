from http import HTTPStatus
from flask import Blueprint
from sqlalchemy import func

from src.database import db
from src.models import Account, Transaction
# Імпортуємо ваші рідні утиліти:
from src.utils.responses import handle_errors, success_response, error_response

account_bp = Blueprint("accounts", __name__, url_prefix="/api/accounts")


@account_bp.route("/<string:requested_id>", methods=["GET"])
@handle_errors
def get_account_details(requested_id: str):
    account = Account.query.filter_by(account_id=requested_id).first()

    if not account:
        return error_response(
            message="Account not found",
            code="NOT_FOUND",
            status_code=HTTPStatus.NOT_FOUND,
        )

    stats = (
        db.session.query(
            func.count(Transaction.id).label("transactions_count"),
            func.max(Transaction.transaction_time).label("last_transaction_time"),
        )
        .filter(Transaction.account_id == account.id)
        .first()
    )

    last_tx_time = (
        stats.last_transaction_time.isoformat()
        if stats and stats.last_transaction_time
        else None
    )

    data = {
        "account": {
            "id": account.id,
            "account_id": account.account_id,
            "user_id": account.user_id,
            "currency_code": account.currency_code,
            "balance": account.balance,
            "credit_limit": account.credit_limit,
            "type": account.type,
            "iban": account.iban,
            "transactions_count": stats.transactions_count if stats else 0,
            "last_transaction_time": last_tx_time,
        }
    }
    return success_response(data=data, status_code=HTTPStatus.OK)